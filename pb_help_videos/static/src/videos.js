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
    static selector = ".pbhv-hint";

    start() {
        this.dialog = this.el.querySelector("dialog");
        this.all = this.el.querySelector(".pbhv-all");
        this.heading = this.dialog.querySelector("#pbhv-title");
        this.listTitle = this.heading.textContent;
        this.back = this.dialog.querySelector(".pbhv-back");
        this.list = this.dialog.querySelector(".pbhv-list");
        this.media = this.dialog.querySelector(".pbhv-media");
        this.library = this.el.ownerDocument.querySelector(".pbhv-library");
        this.directory = (this.library || this.list).querySelector(".pbhv-directory");
        if (!this.directory || !this.dialog.showModal) return; // Keep the ordinary link.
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
            this.restoreDirectory();
            this.opener?.focus({ preventScroll: true });
        });
        this.addListener(this.video, "error", () => {
            if (this.dialog.open && !this.media.hidden && this.video.error) this.error.hidden = false;
        });
        this.registerCleanup(() => {
            this.stop();
            this.restoreDirectory();
        });
        this.addListener(this.all, "click", (event) => {
            if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button > 0) return;
            event.preventDefault();
            this.showList();
        });
        this.addListener(this.back, "click", () => this.showList(true));
        for (const row of this.el.querySelectorAll(".pbhv-related .pbhv-row")) {
            this.addListener(row, "click", () => this.open(row));
        }
        this.rows = new Map();
        for (const row of this.directory.querySelectorAll(".pbhv-row")) {
            this.rows.set(row.dataset.key, row);
            this.addListener(row, "click", () => {
                this.returnRow = row;
                this.open(row);
            });
        }
        // Use only this person's directory. A button never supplies a URL.
        this.addListener(this.el.ownerDocument, "click", (event) => {
            const button = event.target.closest?.("[data-pbhv-open]");
            const row = button && this.rows.get(button.dataset.pbhvOpen);
            if (!row || this.dialog.open) return;
            event.preventDefault();
            this.returnRow = null;
            this.open(row, false, button);
        });
        this.search = this.directory.querySelector("input");
        this.addListener(this.search, "input", () => this.filter(this.search.value));
        this.filter(this.search.value);
        this.addListener(window, "hashchange", () => this.openLink());
        this.openLink();
    }

    openLink() {
        const key = window.location.hash.slice(1);
        if (!key) return;
        const row = this.rows.get(key);
        if (row) {
            this.returnRow = null;
            this.open(row, true);
        } else if (!this.el.ownerDocument.getElementById(key)) {
            // A real anchor belongs to the host page. Never build a media URL from the hash.
            this.showList();
        }
    }

    restoreDirectory() {
        if (this.library && this.directory.parentElement !== this.library) {
            this.library.append(this.directory);
        }
        this.returnRow = null;
    }

    showList(back = false) {
        if (!this.media.hidden) this.stop();
        this.media.hidden = true;
        this.back.hidden = true;
        this.heading.textContent = this.listTitle;
        // On the full library page, reuse its list, search and listeners in the sheet.
        if (this.library && this.directory.parentElement !== this.list) this.list.append(this.directory);
        this.list.hidden = false;
        if (!back) {
            this.search.value = "";
            this.filter("");
            this.list.scrollTop = 0;
            this.returnRow = null;
        }
        if (!this.dialog.open) {
            this.opener = this.all;
            this.dialog.showModal();
        }
        this.dialog.scrollTop = 0;
        (this.returnRow || this.search).focus();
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
        for (const group of this.directory.querySelectorAll(".pbhv-group")) {
            for (const row of group.querySelectorAll(".pbhv-row")) {
                const text = searchable(row.dataset.title + " " + row.dataset.phrases);
                row.hidden = !words.every((word) => text.includes(word));
            }
            group.hidden = !group.querySelector(".pbhv-row:not([hidden])");
            found ||= !group.hidden;
        }
        this.directory.querySelector(".pbhv-empty").hidden = found;
    }

    open(row, linked = false, button = null) {
        const { src, title, lang, pageLang, voices, captions } = row.dataset;
        this.screen = lang;
        this.source = src;
        choose(this.voice, voices.split(","), this.preferences.voice || pageLang, lang);
        const preferred = this.preferences.captions;
        const captionChoices = captions ? captions.split(",") : [];
        // Shared links start with captions without changing a saved Off choice.
        const showCaptions = linked && preferred === "off";
        const answer = button && !button.matches(".pbhv-action");
        const saved = answer && !captionChoices.includes(preferred) ? "off" : preferred;
        choose(this.captions, [...captionChoices, "off"],
            showCaptions ? pageLang : saved || pageLang, lang);
        this.error.hidden = true;
        this.list.hidden = true;
        this.media.hidden = false;
        this.back.hidden = false;
        this.heading.textContent = title;
        const related = this.dialog.querySelector(".pbhv-related");
        if (related) {
            const rows = [...related.querySelectorAll(".pbhv-row")];
            related.hidden = !rows.some((other) => other.dataset.src === src);
            for (const other of rows) other.hidden = other.dataset.src === src;
            related.scrollTop = 0;
        }
        if (!this.dialog.open) {
            this.opener = linked ? this.all : button || row;
            this.dialog.showModal();
        }
        this.dialog.scrollTop = 0;
        this.closeButton.focus({ preventScroll: true });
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
        // A fixed percentage line makes Chrome cut long captions off instead of wrapping them.
        // Count lines up from the bottom so two-line captions stay whole above the controls.
        this.track.onload = () => {
            for (const cue of this.track.track.cues || []) {
                cue.snapToLines = true;
                cue.line = -3;
            }
        };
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
