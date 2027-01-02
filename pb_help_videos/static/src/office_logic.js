// Keep the hub's current tab separate from the action in the address bar.
export function matchesScreen(screen, tag, lens, tab) {
    // The renewals board opens the same register via All contracts.
    if (tag === "pb_people_hub" && lens === "contracts" && screen.tag === "pb_contracts") return true;
    return screen.tag === tag && (!screen.lens || screen.lens === lens)
        && (!screen.tab || screen.tab === tab);
}

// Resolve the picture from the authorised list again at play time. A
// language switch in Learn or the drawer never changes saved preferences.
export function startingGuide(guide, lang) {
    if (lang !== "en" && lang !== "vi" && !(lang === "id" && guide.pictures?.id)) return guide;
    const picture = guide.pictures?.[lang];
    return { ...guide, ...picture, page_lang: lang };
}

export function duration(guide, lang = guide.page_lang) {
    const seconds = guide.pictures?.[lang]?.seconds ?? guide.seconds;
    const [minute, second] = lang === "vi" ? ["phút", "giây"]
        : lang === "id" ? ["mnt", "dtk"] : ["min", "s"];
    const minutes = Math.floor(seconds / 60);
    const prefix = minutes ? minutes + " " + minute + " " : "";
    return prefix + (seconds % 60) + " " + second;
}

export function choices(guide, preferences) {
    function pick(list, preferred) {
        return [preferred, guide.page_lang, guide.lang, "en", ...list].find((v) => list.includes(v));
    }
    return {
        voice: pick(guide.voices, preferences.voice),
        captions: pick([...guide.captions, "off"], preferences.captions),
    };
}

export function preferencesFor(db, uid) {
    const key = "pb.helpVideos.office." + db + "." + uid;
    let saved = {};
    try {
        const value = JSON.parse(localStorage.getItem(key));
        if (value && typeof value === "object") saved = value;
    } catch {
        // Storage can be disabled.
    }
    return {
        saved,
        set(name, value) {
            saved[name] = value;
            try {
                localStorage.setItem(key, JSON.stringify(saved));
            } catch {
                // Keep in memory until the web client closes.
            }
        },
    };
}

export class Playback {
    constructor(video, src) {
        this.video = video;
        this.src = src;
        this.resumeAt = null;
    }

    voice(lang, switching = false) {
        const video = this.video;
        // A second change can arrive before the first file has loaded.
        const play = !switching || (!video.paused && !video.ended);
        this.resumeAt = switching ? (this.resumeAt ?? video.currentTime) : null;
        video.src = this.src + "." + lang + ".mp4";
        if (play) video.play().catch(() => {}); // Native controls remain available.
    }

    ready() {
        if (this.resumeAt !== null && this.video.readyState) {
            this.video.currentTime = Math.min(this.resumeAt, this.video.duration);
            this.resumeAt = null;
        }
    }

    captions(lang, label, onError) {
        this.track?.remove();
        this.track = null;
        if (lang === "off") return;
        const track = document.createElement("track");
        this.track = track;
        track.kind = "captions";
        track.label = label;
        track.srclang = lang;
        track.default = true;
        // Percentage lines can clip wrapped cues in Chrome. Count lines
        // from the edge, keeping the top placement for low controls.
        track.onload = () => {
            if (this.track !== track) return;
            for (const cue of track.track.cues || []) {
                const top = !cue.snapToLines && cue.line === 10;
                cue.snapToLines = true;
                cue.line = top ? 1 : -3;
            }
        };
        track.onerror = () => {
            if (this.track === track) onError();
        };
        track.src = this.src + "." + lang + ".vtt";
        this.video.append(track);
        track.track.mode = "showing";
    }

    stop() {
        this.resumeAt = null;
        this.captions("off");
        this.video.pause();
        this.video.removeAttribute("src");
        this.video.load();
    }
}

// The catalogue group can describe a recording batch. The library follows
// the screen where the person actually does the work.
export function officeArea(guide) {
    switch (guide.screen?.tag) {
        case "pb_home_hub":
        case "pb_compliance_hub":
        case "pb_insights_hub":
        case "payai_chat_full": return "Across areas";
        case "pb_access_board":
        case "pb_approval_matrix":
        case "pb_company_profile":
        case "pb_workforce_setup_studio":
        case "pb_formula_studio":
        case "pb_statutory":
        case "pb_doc_studio":
        case "pb_bank_layouts": return "Set-up";
        case "pb_pay_hub": return "Payroll";
        case "pb_hiring_hub": return "Hiring";
        case "pb_people_hub":
        case "pb_new_hire_studio":
        case "pb_contracts": return "People";
        case "pb_leave_set_up":
        case "pb_leave_policies":
        case "pb_workforce": return "Workforce";
        default: return ["Payroll", "People", "Workforce"].includes(guide.group) ? guide.group : "Other";
    }
}
