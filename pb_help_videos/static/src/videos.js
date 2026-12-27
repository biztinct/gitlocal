import { Interaction } from "@web/public/interaction";
import { registry } from "@web/core/registry";

function searchable(text) {
    return text.toLocaleLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/đ/g, "d");
}

export class HelpVideos extends Interaction {
    static selector = ".pbhv";

    start() {
        this.dialog = this.el.querySelector("dialog");
        this.video = this.dialog.querySelector("video");
        this.track = this.video.querySelector("track");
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
        const { src, title, lang, captions } = row.dataset;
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
        this.video.src = src + ".mp4";
        if (captions) {
            this.track.srclang = lang;
            this.track.src = src + ".vtt?exact=1";
            if (!this.track.parentNode) this.video.append(this.track);
            this.track.track.mode = "showing";
        } else {
            this.track.remove();
            this.track.removeAttribute("src");
        }
        // A browser may require a second tap. Native controls remain available.
        this.video.play().catch(() => {});
    }

    stop() {
        this.video.pause();
        this.video.removeAttribute("src");
        this.track.removeAttribute("src");
        this.video.load();
    }
}

registry.category("public.interactions").add("pb_help_videos.player", HelpVideos);
