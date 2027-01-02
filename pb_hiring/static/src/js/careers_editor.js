/** @odoo-module **/
import { Component, onPatched, onWillStart, onWillDestroy, useEffect, useRef, useState } from "@odoo/owl";
import { useSetupAction } from "@web/search/action_hook";
import { ConfirmationDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
import { router } from "@web/core/browser/router";
import { rpc } from "@web/core/network/rpc";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { ic } from "@pb_import_kit/js/import_icons";

function channels(hex) {
    return [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16));
}
// Match careers_look.section_tokens using the current edits, even when the
// preview is still rendering a previous palette or section order.
function sectionBackground(values, key, style) {
    const {main, background, bands, order} = values;
    let kind = style.bg;
    if (kind === "page" && bands && order.indexOf(key) % 2) kind = "tint";
    if (kind === "tint") {
        // Clamped bytes round half-way values to even, as Python round() does.
        const rgb = new Uint8ClampedArray(channels(main).map(c => .09 * c + .91 * 255));
        return "#" + Array.from(rgb, c => c.toString(16).padStart(2, "0")).join("");
    }
    return {page: background, white: "#ffffff", main, dark: "#152033", own: style.colour}[kind];
}
function light(hex) {
    return channels(hex).reduce((sum, value, i) => {
        const c = value / 255;
        return sum + [0.2126, 0.7152, 0.0722][i] *
            (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
    }, 0);
}
export function contrast(a, b) {
    const x = light(a), y = light(b);
    return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05);
}
// First passing shade in each direction, choosing the smaller colour change.
export function nearest(hex, bg) {
    const rgb = channels(hex);
    let best = hex, distance = Infinity;
    for (const end of [0, 255]) {
        for (let i = 0; i <= 255; i++) {
            const shade = rgb.map(v => Math.round(v + (end - v) * i / 255));
            const candidate = "#" + shade.map(v => v.toString(16).padStart(2, "0")).join("");
            if (contrast(candidate, bg) >= 4.5) {
                const diff = shade.reduce((s, v, j) => s + (v - rgb[j]) ** 2, 0);
                if (diff < distance) { best = candidate; distance = diff; }
                break;
            }
        }
    }
    return best;
}

// Keep the descriptions and field order together. The server owns the choices,
// the list and text limits, and which rows may move or have a different style.
function contentForms() {
    return {
        notice: [_t("Announcement bar"), _t("One short line at the very top, for news or an event."), ["text"]],
        banner: [_t("Banner"), _t("The big heading visitors see first."),
            ["heading", "line", "banner_look", "banner", "banner_align", "banner_height", "banner_button"]],
        stats: [_t("Numbers"), _t("Three or four big numbers about your company."), ["title", "items"], _t("Add a number")],
        about: [_t("About us"), _t("A short text about the company with a photo."), ["about_title", "about", "about_side", "photo"]],
        benefits: [_t("Why join us"), _t("Tiles for benefits such as health cover, learning and flexible work."),
            ["title", "items"], _t("Add a benefit")],
        gallery: [_t("Photos of life here"), _t("A group of photos of your offices, teams and events."),
            ["title", "look", "photos"], _t("Add a photo")],
        quotes: [_t("What our people say"), _t("Short quotes from staff with their name and job."),
            ["title", "items"], _t("Add a quote")],
        video: [_t("Video"), _t("A video from YouTube or Vimeo. It only loads when the visitor presses play."), ["title", "url"]],
        steps: [_t("How we hire"), _t("The steps a candidate goes through, so they know what to expect."),
            ["title", "items"], _t("Add a step")],
        roles: [_t("Open roles"), _t("The list of roles. It is always on the page."),
            ["roles_title", "layout", "facts", "filters", "sort", "mark_new", "per_page", "empty"]],
        places: [_t("Where we work"), _t("Your offices or countries, each with a short line."),
            ["title", "items"], _t("Add a place")],
        faq: [_t("Questions and answers"), _t("Common questions from candidates. Each one opens when pressed."),
            ["title", "items"], _t("Add a question")],
        pool: [_t("No role for you yet?"), _t("Lets a visitor leave their CV when no open role fits."), ["title", "text", "button"]],
        footer: [_t("Footer"), _t("Links and social pages at the bottom."), ["links", "social"], _t("Add a link")],
    };
}

// Copy plain values without serialising several megabytes of picture data on every key.
function snapshot(value) {
    if (Array.isArray(value)) return value.map(snapshot);
    if (value && typeof value === "object") {
        return Object.fromEntries(Object.entries(value).map(([k, v]) => [k, snapshot(v)]));
    }
    return value;
}

// Match careers_look's address checks before sending the sample. Keep the raw
// path: URL normalisation could turn a rejected video path into a valid one.
function validAddress(value, kind) {
    if (!value) return kind !== "link";
    if (/[\s\x00-\x1f<>"\\]/.test(value)) return false;
    const match = /^https:\/\/([^/?#]+)([^?#]*)(?:\?([^#]*))?/i.exec(value);
    if (!match) return false;
    const host = match[1].toLowerCase();
    if (kind === "link") {
        if (!/^[a-z0-9.-]+(?::\d+)?$/.test(host)) return false;
        try {
            const url = new URL(value);
            return url.port !== "0" && /\.[a-z0-9-]+$/i.test(url.hostname);
        } catch { return false; }
    }
    if (!/^(?:[a-z0-9-]+\.)+[a-z]+$/.test(host)) return false;
    if (kind !== "video") return ("." + host).endsWith("." + kind + ".com");
    const path = match[2];
    if (["vimeo.com", "www.vimeo.com", "player.vimeo.com"].includes(host)) {
        return /^\/(?:video\/)?[1-9]\d{0,11}\/?$/.test(path);
    }
    if (["youtu.be", "www.youtu.be"].includes(host)) return /^\/[\w-]{11}\/?$/.test(path);
    if (!["youtube.com", "www.youtube.com", "m.youtube.com"].includes(host)) return false;
    if (path !== "/watch") return /^\/(?:embed|shorts|live)\/[\w-]{11}\/?$/.test(path);
    const codes = new URLSearchParams("?" + (match[3] || "")).getAll("v").filter(Boolean);
    return codes.length === 1 && /^[\w-]{11}$/.test(codes[0]);
}

// The app dialog owns Escape and the focus trap. Put the safe action first
// for both initial focus and the dialog's keyboard shortcut.
class CareersConfirmation extends ConfirmationDialog {
    static template = "pb_hiring.CareersConfirmation";

    setup() {
        super.setup();
        const safe = useRef("safe");
        useEffect(() => { safe.el.focus(); }, () => []);
    }
}

export class CareersEditor extends Component {
    static template = "pb_hiring.CareersEditor";
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.dialog = useService("dialog");
        this.state = useState({ data: null, busy: false, error: "", notice: "", phone: false,
            language: "en", sample: "", sampleError: "", updating: false, scale: 1, dirty: false, tab: "sections", open: "", style: false,
            chooser: false, flash: "", over: "", canUndo: false, invalid: {links: []},
            height: 1, hits: [], issues: {}, announcement: "", fileError: "" });
        this.languages = [["en", "English"], ["vi", "Tiếng Việt"], ["id", "Bahasa Indonesia"]];
        this.colours = [["main", _t("Main colour")], ["button", _t("Button colour")],
            ["background", _t("Background colour")]];
        this.icons = new Map();
        this.pictureNames = new Map();
        this.booleans = {true: _t("Yes"), false: _t("No")};
        this.forms = contentForms();
        this.tabs = {sections: _t("Sections"), style: _t("Style"), history: _t("History")};
        this.labels = {
            heading: _t("Heading"), line: _t("Line under the heading"), banner_look: _t("Background"),
            banner: _t("Banner photo"), banner_align: _t("Words sit"), banner_height: _t("Height"),
            banner_button: _t("Button words"), about_title: _t("Title"), about: _t("Text"),
            about_side: _t("Photo sits"), photo: _t("About us photo"), logo: _t("Logo"),
            title: _t("Title"), text: _t("Text"), button: _t("Button words"), look: _t("Layout"),
            url: _t("Video link"), roles_title: _t("Title"), layout: _t("List layout"),
            facts: _t("Show on each role"), filters: _t("Filters"), sort: _t("Order"),
            mark_new: _t("Mark new roles"), per_page: _t("Roles on one page"),
            empty: _t("Words when there are no roles"), number: _t("Number"), label: _t("Words"),
            quote: _t("Quote"), who: _t("Name and job"), q: _t("Question"), a: _t("Answer"),
            font: _t("Font"), head: _t("Heading size"), corners: _t("Corners"), buttons: _t("Buttons"),
            gap: _t("Space between sections"), bands: _t("Tint every second section"),
            menu: _t("Top bar with logo and menu"), bg: _t("Background"), align: _t("Words sit"),
        };
        this.options = {
            square: _t("Square"), soft: _t("Soft"), round: _t("Rounded corners"), corners: _t("Same as corners"),
            pill: _t("Pill"), normal: _t("Normal"), large: _t("Large"), tight: _t("Tight"),
            comfortable: _t("Comfortable"), airy: _t("Airy"), left: _t("Left"), right: _t("Right"),
            centre: _t("Centre"), none: _t("No photo"), colour: _t("Colour"), photo: _t("Photo"),
            side: _t("Photo on the right"), short: _t("Short"), medium: _t("Medium"), tall: _t("Tall"),
            rows: _t("Rows"), cards: _t("Cards"), teams: _t("Group by team"), 0: _t("All"),
            mosaic: _t("Mosaic"), row: _t("One row"), page: _t("Page style"), white: _t("White"),
            tint: _t("Light tint"), main: _t("Main colour"), dark: _t("Dark"), own: _t("Own colour"),
        };
        this.panel = useRef("fields");
        this.addButton = useRef("addButton");
        const closeChooser = useRef("closeChooser");
        useEffect((close) => {
            if (!close) return;
            close.focus();
            return () => this.addButton.el?.focus();
        }, () => [closeChooser.el]);
        this.iframe = useRef("iframe");
        this.origin = this.props.action?.params || {};
        // Scope all calls to the originating website or role. The ORM checks
        // membership for allowed_company_ids and the facade checks write access.
        const company = this.origin.from === "public" ? Number(router.current.careers_company) : this.origin.company;
        this.callOptions = company ? {context: {allowed_company_ids: [company]}} : {};
        useSetupAction({
            beforeLeave: () => this.canLeave(),
            beforeUnload: ev => {
                if (this.state.dirty || this.state.busy) { ev.preventDefault(); ev.returnValue = ""; }
            },
        });
        this.filters = {search: _t("Search"), place: _t("Place"), team: _t("Team"), type: _t("Job type"), date: _t("Date")};
        this.sets = [_t("Iris"), _t("Ocean"), _t("Harvest"), _t("Berry"), _t("Clay"), _t("Midnight")];
        this.frame = useRef("sample");
        this.generation = 0;
        onPatched(() => {
            if (this.returnFocus && !this.state.busy) this.focusTrigger();
            if (this.focusField) {
                const input = this.panel.el.querySelector(`[data-field="${this.focusField}"]`);
                this.focusField = "";
                input?.scrollIntoView({block: "center"});
                input?.focus({preventScroll: true});
            }
            if (this.focusMove) {
                const {selector, direction} = this.focusMove;
                this.focusMove = null;
                const row = this.panel.el.querySelector(selector);
                (row?.querySelector('[data-move="' + direction + '"]:enabled') ||
                    row?.querySelector("[data-move]:enabled"))?.focus();
            }
            if (this.pendingHighlight) {
                this.highlight(this.pendingHighlight);
                this.pendingHighlight = "";
            }
        });
        useEffect((el, phone) => {
            if (!el) return;
            const size = new ResizeObserver(([entry]) => {
                this.state.scale = Math.min(1, entry.contentRect.width / (phone ? 390 : 1280)) || 1;
            });
            size.observe(el);
            return () => size.disconnect();
        }, () => [this.frame.el, this.state.phone]);
        useEffect(() => this.measureSoon(), () => [this.state.scale, this.state.phone]);
        onWillDestroy(() => {
            clearTimeout(this.timer);
            clearTimeout(this.updateTimer);
            clearTimeout(this.flashTimer);
            cancelAnimationFrame(this.scrollFrame);
            cancelAnimationFrame(this.dragFrame);
            cancelAnimationFrame(this.measureFrame);
            this.sampleObserver?.disconnect();
            this.generation++;
            this.queued = false;
        });
        onWillStart(() => this.load());
    }
    icon(name) {
        if (!this.icons.has(name)) this.icons.set(name, ic(name, 16));
        return this.icons.get(name);
    }
    get backLabel() {
        const {from} = this.origin;
        if (from === "public") return _t("Careers page");
        if (from === "studio") return _t("Open a role");
        if (from === "home" || from === "publish") return _t("Hiring");
        return _t("Hiring set-up");
    }
    get values() { return this.state.data.values; }
    get hidden() { return this.state.data.sections.filter(key => !this.values.order.includes(key)); }
    get styled() { return this.state.data.stylable.filter(key => this.values.styles[key]); }
    get weak() { return contrast(this.values.main, this.values.background) < 4.5; }
    get frameStyle() {
        const scale = this.state.scale;
        return `width:${this.state.phone ? 390 : 1280}px;height:${this.state.height}px;transform:scale(${scale})`;
    }
    changeLanguage(language) { this.state.language = language; this.preview(); }
    preview() {
        clearTimeout(this.timer);
        this.queued = false;
        const generation = ++this.generation;
        // The sample endpoint requires English for visible translations too.
        // Keep the last good page until the named field is fixed or hidden.
        if (Object.values(this.state.issues).some(issue => issue.needsEnglish)) {
            this.state.sampleError = "";
            this.finishPreview();
            return;
        }
        this.timer = setTimeout(() => this.refresh(generation), 280);
    }
    finishPreview() {
        clearTimeout(this.updateTimer);
        this.awaitingFrame = false;
        this.state.updating = false;
    }
    async refresh(generation) {
        if (this.loading) { this.queued = true; return; }
        this.loading = true;
        clearTimeout(this.updateTimer);
        this.awaitingFrame = false;
        if (this.state.sample) {
            this.updateTimer = setTimeout(() => {
                if (generation === this.generation) this.state.updating = true;
            }, 400);
        }
        const language = this.state.language;
        try {
            const links = this.values.links.filter(l => l.label.en?.trim() && l.url);
            const html = await rpc("/hiring/careers/sample", {
                context: this.callOptions.context || {allowed_company_ids: [this.state.data.company_id]},
                company_id: this.state.data.company_id, language, values: {...this.values, links},
            });
            if (generation !== this.generation) return;
            const doc = new DOMParser().parseFromString(html, "text/html");
            const root = doc.querySelector("[data-careers]");
            if (!root) throw new Error();
            const css = [...doc.querySelectorAll('link[rel="stylesheet"]')]
                .filter(el => new URL(el.getAttribute("href"), location.href).origin === location.origin)
                .map(el => el.outerHTML).join("");
            // The parent owns scrolling and all interaction, including the hit areas.
            root.querySelectorAll("script,iframe,object,embed").forEach(el => el.remove());
            root.querySelectorAll("a,button,input,select,textarea,summary,[tabindex]").forEach(el => {
                el.removeAttribute("href");
                el.setAttribute("inert", "");
            });
            const style = "<style>html,body,#wrap[data-careers]{height:auto!important;min-height:0!important}" +
                "html,body{margin:0;overflow:hidden}</style>";
            const sample = `<!doctype html><html lang="${language}"><head>${css}${style}</head><body>${root.outerHTML}</body></html>`;
            if (sample === this.state.sample && this.pendingSection) {
                this.highlight(this.pendingSection);
                this.pendingSection = "";
            }
            this.awaitingFrame = sample !== this.state.sample;
            this.state.sample = sample;
            this.state.sampleError = "";
        } catch (e) {
            if (generation === this.generation) {
                this.state.sampleError = e.data?.message || _t("The preview could not be loaded. Try again.");
            }
        } finally {
            this.loading = false;
            if (generation === this.generation && !this.awaitingFrame) this.finishPreview();
            if (this.queued) { this.queued = false; this.refresh(this.generation); }
        }
    }
    sampleReady(ev) {
        if (this.awaitingFrame) this.finishPreview();
        this.sampleObserver?.disconnect();
        const root = ev.target.contentDocument?.querySelector("[data-careers]");
        if (!root) return;
        this.sampleObserver = new ResizeObserver(() => this.measureSoon());
        this.sampleObserver.observe(root);
        for (const section of root.querySelectorAll("[data-pc-section]")) this.sampleObserver.observe(section);
        this.loadedSection = this.pendingSection;
        this.pendingSection = "";
        this.measureSoon();
    }
    measureSoon() {
        if (this.measureFrame) return;
        this.measureFrame = requestAnimationFrame(() => {
            this.measureFrame = null;
            const root = this.iframe.el?.contentDocument?.querySelector("[data-careers]");
            if (!root) return;
            const scale = this.state.scale;
            const hits = [];
            for (const section of root.querySelectorAll("[data-pc-section]")) {
                const key = section.dataset.pcSection;
                if (!this.values.order.includes(key)) continue;
                const {top, left, width, height} = section.getBoundingClientRect();
                hits.push({key, style: `top:${top * scale}px;left:${left * scale}px;` +
                    `width:${width * scale}px;height:${height * scale}px`});
            }
            this.state.height = Math.max(1, Math.ceil(root.getBoundingClientRect().bottom));
            if (this.loadedSection || hits.length !== this.state.hits.length ||
                    hits.some((hit, i) => hit.key !== this.state.hits[i].key || hit.style !== this.state.hits[i].style)) {
                this.state.hits = hits;
                this.pendingHighlight = this.loadedSection;
                this.loadedSection = "";
            }
        });
    }
    highlight(key) {
        const hit = this.frame.el?.querySelector(`[data-hit="${key}"]`);
        if (!hit) return;
        this.frame.el.scrollTop = hit.offsetTop - 12;
        hit.animate([{outline: "5px solid #5a4bb0", outlineOffset: "-5px"},
            {outline: "5px solid transparent", outlineOffset: "-5px"}], 1500);
    }
    reveal(key) {
        clearTimeout(this.flashTimer);
        this.state.flash = key;
        this.flashTimer = setTimeout(() => this.state.flash = "", 1500);
        cancelAnimationFrame(this.scrollFrame);
        this.scrollFrame = requestAnimationFrame(() => {
            this.panel.el?.querySelector(`[data-row="${key}"] .pbce-head`)?.scrollIntoView({block: "center"});
        });
    }
    openRow(key, fromSample = false) {
        if (!this.values.order.includes(key)) return;
        const close = !fromSample && this.state.open === key;
        Object.assign(this.state, {tab: "sections", open: close ? "" : key, style: false, chooser: false});
        if (!close) {
            if (fromSample) this.reveal(key);
            else this.highlight(key);
        }
    }
    endTyping() {
        this.typing = null;
        if (this.writingAddress) {
            this.writingAddress = "";
            this.reviewFields();
        }
    }
    edit(change, key = "", input = null) {
        if (this.state.busy) return;
        const now = Date.now();
        if (!input || input !== this.typing || now - this.lastInput >= 1000) {
            this.previous = {values: snapshot(this.values), invalid: snapshot(this.state.invalid),
                dirty: this.state.dirty, key};
        }
        this.typing = input;
        this.lastInput = now;
        change();
        this.reviewFields();
        Object.assign(this.state, {canUndo: true, dirty: true, notice: "", error: "", fileError: ""});
        if (key) { this.pendingSection = key; this.reveal(key); }
        this.preview();
    }
    undo() {
        if (!this.previous || this.state.busy) return;
        this.endTyping();
        const {values, invalid, dirty, key} = this.previous;
        this.state.invalid = invalid;
        this.state.data.values = values;
        this.state.announcement = _t("Change undone.");
        this.reviewFields();
        this.previous = null;
        Object.assign(this.state, {canUndo: false, dirty, notice: "", error: "", fileError: ""});
        if (!values.order.includes(this.state.open)) this.state.open = "";
        this.pendingSection = values.order.includes(key) ? key : "";
        if (this.pendingSection) this.reveal(key);
        this.preview();
    }
    set(obj, field, value, input = null) {
        if (obj[field] !== value) this.edit(() => obj[field] = value, "", input);
    }
    // Incomplete input belongs to the control, never to the preview or save payload.
    address(obj, kind, input, index = null) {
        const isLink = kind === "link";
        const errors = isLink ? this.state.invalid.links : this.state.invalid;
        const key = isLink ? index : kind;
        const field = isLink || kind === "video" ? "url" : kind;
        this.writingAddress = isLink ? "link-" + index : kind === "video" ? "" : kind;
        this.edit(() => {
            if (!input.value || validAddress(input.value, kind)) {
                obj[field] = input.value;
                delete errors[key];
            } else {
                errors[key] = input.value;
            }
        }, "", input);
    }
    get firstIssue() {
        const issues = Object.values(this.state.issues);
        return issues.find(issue => issue.needsEnglish && issue.part === this.state.open)
            || issues.find(issue => issue.blocking) || issues[0];
    }
    // Check translated fields as soon as their section is shown. Addresses
    // wait for blur and unfinished rows wait for a save or publish attempt.
    reviewFields(mode = this.reviewMode) {
        const {invalid, data} = this.state;
        const issues = {};
        const add = (part, id, message, {blocking = true, needsEnglish = false} = {}) => {
            issues[id] = {part, id, message, blocking, needsEnglish};
        };
        const filled = words => Object.values(words).some(value => value.trim());
        if (this.values.order.includes("notice") && !this.values.blocks.notice.text.en?.trim()) {
            const translated = filled(this.values.blocks.notice.text);
            add("notice", "notice-text", _t("Announcement bar — add your announcement in English or hide the bar."),
                {blocking: mode === "publish" || translated, needsEnglish: translated});
        }
        if (invalid.video != null) {
            add("video", "video", _t("Video — enter a full YouTube or Vimeo link."));
        }
        for (const [network, label] of Object.entries(data.options.social)) {
            if (invalid[network] != null && this.writingAddress !== network) {
                add("footer", network, _t("Footer — enter the full https:// link to your %s page.", label));
            }
        }
        this.values.links.forEach((link, i) => {
            const id = "link-" + i;
            if (this.writingAddress !== id && (invalid.links[i] != null || (mode && !link.url && filled(link.label)))) {
                add("footer", id, _t("Footer — enter a web address like https://example.com in row %s.", i + 1));
            }
            if (mode && (link.url || filled(link.label)) && !link.label.en?.trim()) {
                add("footer", "label-" + i, _t("Footer — add the English link text in row %s, or remove the row.", i + 1));
            }
        });
        for (const part of this.values.order) {
            const block = this.values.blocks[part] || this.values;
            const title = this.forms[part][0];
            const publish = mode === "publish";
            for (const field of this.forms[part][2]) {
                const inBlock = data.limits.blocks[part]?.[field];
                if (!inBlock && !data.limits.texts[field]) continue;
                if (part === "notice") continue;  // Always checked, even before the first save.
                const required = part === "pool" && field === "button";
                const words = block[field];
                // Unedited translations from an earlier page may predate the English requirement.
                if (!inBlock && this.originalOrder.includes(part) && this.originalText[field] === JSON.stringify(words)) continue;
                if (words.en?.trim()) continue;
                const needsEnglish = filled(words);
                if (needsEnglish || (publish && required)) {
                    add(part, part + "-" + field, _t("%s — add the English words for %s.", title, this.labels[field]),
                        {needsEnglish});
                }
            }
            if (part === "video" && publish && !block.url && !issues.video) {
                add(part, "video", _t("Video — enter a full YouTube or Vimeo link."));
            }
            if (part === "gallery") {
                block.photos.forEach(({alt}, i) => {
                    if (filled(alt) && !alt.en?.trim()) {
                        add(part, "alt-" + i, _t("%s — add the English description for photo %s.", title, i + 1),
                            {needsEnglish: true});
                    }
                });
                if (publish && !block.photos.length) {
                    add(part, "photos", _t("%s — add a photo or hide this section.", title));
                }
            }
            if (!block.items) continue;
            let count = 0;
            block.items.forEach((row, i) => {
                if (!Object.values(row).some(v => typeof v === "string" ? v.trim() : filled(v))) return;
                count++;
                for (const [name, value] of Object.entries(row)) {
                    if (name === "number" ? value.trim() : value.en?.trim()) continue;
                    const needsEnglish = name !== "number" && filled(value);
                    if (!mode && !needsEnglish) continue;
                    const message = name === "number"
                        ? _t("%s — add a number in row %s, or remove the row.", title, i + 1)
                        : _t("%s — add the English words for %s in row %s, or remove the row.", title, this.labels[name], i + 1);
                    add(part, part + "-" + name + "-" + i, message, {blocking: publish || needsEnglish, needsEnglish});
                }
            });
            if (publish && !count) {
                const field = Object.keys(data.limits.fields[part])[0];
                add(part, block.items.length ? part + "-" + field + "-0" : part + "-items",
                    _t("%s — fill in one row or hide this section.", title));
            }
        }
        this.state.issues = issues;
        this.reviewMode = Object.keys(issues).length ? mode : "";
    }
    showIssue() {
        const issue = this.firstIssue;
        if (!issue) return;
        this.openRow(issue.part, true);
        cancelAnimationFrame(this.scrollFrame);
        this.focusField = issue.id;
    }
    ready(action) {
        this.endTyping();
        this.reviewFields(action);
        if (!this.firstIssue?.blocking) return true;
        this.showIssue();
        return false;
    }
    confirmLive(event, version = null) {
        if (!version && !this.ready("publish")) return;
        const trigger = event.currentTarget;
        this.dialog.add(CareersConfirmation, {
            title: version ? _t("Use this version") : _t("Put it live"),
            body: version ? _t("Replace the public page and draft with the chosen version?")
                : _t("Replace the public page with these choices?"),
            cancelLabel: _t("Cancel"), confirmLabel: _t("Confirm"),
            cancel: () => {},
            confirm: () => this.save(version ? "restore" : "publish", version),
        }, {onClose: () => {
            this.returnFocus = trigger;
            this.focusTrigger();
        }});
    }
    focusTrigger() {
        // A restore can evict the oldest version from a full history.
        const target = this.returnFocus.isConnected ? this.returnFocus : this.panel.el?.querySelector(".pbce-version");
        // The save may have finished before Owl re-enables the controls.
        if (target?.matches(":disabled")) return;
        this.returnFocus = null;
        target?.focus();
    }
    choose(palette) {
        this.edit(() => this.colours.forEach(([key], i) => this.values[key] = palette[i]));
    }
    fix() { this.set(this.values, "main", nearest(this.values.main, this.values.background)); }
    toggle(key, option) {
        const list = this.values[key];
        this.set(this.values, key, list.includes(option) ? list.filter(v => v !== option) : [...list, option]);
    }
    setStyle(key, field, value, input = null) {
        const data = this.state.data;
        const current = this.values.styles[key] || data.style_defaults;
        const style = {...current, [field]: value};
        if (field === "bg" && value === "own") style.colour = sectionBackground(this.values, key, current);
        const own = Object.keys(style).some(k => (k !== "colour" || style.bg === "own") && style[k] !== data.style_defaults[k]);
        this.edit(() => {
            if (own) this.values.styles[key] = style;
            else delete this.values.styles[key];
        }, "", input);
    }
    resetStyle(key) { this.edit(() => delete this.values.styles[key]); }
    chooserKey(event) {
        if (event.key !== "Escape") return;
        event.preventDefault();
        event.stopPropagation();
        this.state.chooser = false;
    }
    show(key) {
        if (!this.hidden.includes(key)) return;
        const {order} = this.values;
        this.edit(() => order.splice(key === this.state.data.first ? 0 : order.length - 1, 0, key), key);
        this.openRow(key);
        if (this.firstIssue?.part === key && this.firstIssue.needsEnglish) this.showIssue();
        this.state.announcement = _t("%s added. Now %s of %s.", this.forms[key][0], order.indexOf(key) + 1, order.length);
    }
    hide(key) {
        if (this.state.data.fixed.includes(key)) return;
        if (this.pendingSection === key) this.pendingSection = "";
        this.edit(() => {
            this.values.order = this.values.order.filter(k => k !== key);
            // Hidden sections keep their last valid content. Undo also recovers unfinished input.
            if (key === "video") delete this.state.invalid.video;
        });
        if (this.state.open === key) this.state.open = "";
        this.state.announcement = _t("%s hidden.", this.forms[key][0]);
    }
    movable(key) { return key && key !== this.state.data.first && key !== this.state.data.last; }
    moveLabel(key, up) {
        return up ? _t("Move %s up", this.forms[key][0]) : _t("Move %s down", this.forms[key][0]);
    }
    hideLabel(key) { return _t("Hide %s", this.forms[key][0]); }
    move(key, index, direction = "") {
        const {order} = this.values;
        const from = order.indexOf(key);
        if (from < 0 || from === index || !this.movable(key) || !this.movable(order[index])) return;
        if (direction) this.focusMove = {selector: `[data-row="${key}"] .pbce-head`, direction};
        this.edit(() => order.splice(index, 0, order.splice(from, 1)[0]), key);
        this.state.announcement = index < from
            ? _t("%s moved up. Now %s of %s.", this.forms[key][0], index + 1, order.length)
            : _t("%s moved down. Now %s of %s.", this.forms[key][0], index + 1, order.length);
    }
    startDrag(key, ev) {
        if (ev.button !== 0 || !ev.isPrimary || this.state.busy) return;
        ev.currentTarget.setPointerCapture(ev.pointerId);
        let box = this.panel.el;
        while (box && !(box.scrollHeight > box.clientHeight && /^(auto|scroll)$/.test(getComputedStyle(box).overflowY))) {
            box = box.parentElement;
        }
        this.drag = {key, id: ev.pointerId, box: box || document.scrollingElement};
    }
    dragOver(ev) {
        if (this.drag?.id !== ev.pointerId) return;
        this.drag.x = ev.clientX;
        this.drag.y = ev.clientY;
        cancelAnimationFrame(this.dragFrame);
        this.scrollDrag();
    }
    scrollDrag() {
        const {x, y, box} = this.drag;
        const row = document.elementFromPoint(x, y)?.closest("[data-row]");
        const key = row?.dataset.row;
        this.state.over = this.movable(key) && this.panel.el.contains(row) ? key : "";
        const bounds = box === document.scrollingElement
            ? {top: 0, bottom: window.innerHeight} : box.getBoundingClientRect();
        const top = Math.max(0, bounds.top);
        const bottom = Math.min(window.innerHeight, bounds.bottom);
        const delta = y < top + 48 ? -12 : y > bottom - 48 ? 12 : 0;
        if (delta && (delta < 0 ? box.scrollTop > 0 : box.scrollTop + box.clientHeight < box.scrollHeight)) {
            box.scrollBy(0, delta);
            this.dragFrame = requestAnimationFrame(() => this.scrollDrag());
        }
    }
    endDrag(ev) {
        if (this.drag?.id !== ev.pointerId) return;
        cancelAnimationFrame(this.dragFrame);
        if (ev.type === "pointerup") this.move(this.drag.key, this.values.order.indexOf(this.state.over));
        this.drag = null;
        this.state.over = "";
    }
    addItem(key, list) {
        const {limits} = this.state.data;
        if (list.length >= (limits.items[key] || limits.links)) return;
        const item = key === "footer" ? {url: "", label: {}} :
            Object.fromEntries(Object.keys(limits.fields[key]).map(k => [k, k === "number" ? "" : {}]));
        this.edit(() => list.push(item));
        this.state.announcement = _t("%s — row %s added.", this.forms[key][0], list.length);
    }
    shift(list, i, delta) {
        if (i + delta < 0 || i + delta >= list.length) return;
        this.focusMove = {selector: `[data-item="${i + delta}"]`, direction: delta < 0 ? "up" : "down"};
        this.edit(() => {
            const move = rows => rows.splice(i + delta, 0, rows.splice(i, 1)[0]);
            if (list === this.values.links) {
                this.state.invalid.links.length = list.length;
                move(this.state.invalid.links);
            }
            move(list);
        });
        this.state.announcement = _t("Row moved. Now %s of %s.", i + delta + 1, list.length);
    }
    remove(list, i) {
        this.edit(() => {
            if (list === this.values.links) this.state.invalid.links.splice(i, 1);
            list.splice(i, 1);
        });
        this.state.announcement = _t("Row %s removed.", i + 1);
    }
    async image(obj, key, event) {
        const file = event.target.files[0];
        const fieldId = event.target.dataset.field;
        event.target.value = "";
        if (!file || this.state.busy) return;
        this.state.error = "";
        this.state.fileError = "";
        if (!["image/jpeg", "image/png", "image/webp"].includes(file.type) || file.size > this.state.data.limits.image_bytes) {
            this.state.fileError = fieldId;
            this.state.error = _t("Choose a PNG, JPG or WebP image up to 5 MB.");
            return;
        }
        this.state.busy = true;
        try {
            const reader = new FileReader();
            const url = await new Promise((resolve, reject) => {
                reader.onload = () => resolve(reader.result);
                reader.onerror = reject;
                reader.readAsDataURL(file);
            });
            this.state.busy = false;
            // Keep file names local and out of the snapshot sent to the server.
            const retained = [this.values.logo, this.values.banner, this.values.photo,
                ...this.values.blocks.gallery.photos.map(photo => photo.image)];
            for (const key of this.pictureNames.keys()) {
                if (!retained.includes(key)) this.pictureNames.delete(key);
            }
            this.pictureNames.set(url, file.name);
            if (!Array.isArray(obj)) {
                this.set(obj, key, url);
            } else if (key < this.state.data.limits.items.gallery) {
                this.edit(() => obj.push({image: url, alt: {}}));
                this.state.announcement = _t("%s — row %s added.", this.forms.gallery[0], obj.length);
            }
        } catch {
            this.state.fileError = fieldId;
            this.state.error = _t("This picture could not be read. Use a PNG, JPG or WebP file up to 5 MB.");
        } finally { this.state.busy = false; }
    }
    setData(data) {
        this.state.data = data;
        this.pictureNames.clear();
        this.originalOrder = [...data.values.order];
        this.originalText = Object.fromEntries(Object.keys(data.limits.texts)
            .map(key => [key, JSON.stringify(data.values[key])]));
        this.state.fileError = "";
    }
    async load() {
        this.state.error = "";
        try {
            this.setData(await this.orm.call("pb.hiring", "careers_editor", [], this.callOptions));
            this.reviewFields();
            this.preview();
        } catch (e) {
            this.state.error = e.data?.message || _t("The page could not be opened.");
        }
    }
    async save(action, version = null) {
        if (this.state.busy || (action !== "restore" && !this.ready(action))) return;
        this.endTyping();
        const data = this.state.data;
        this.state.busy = true;
        this.state.error = this.state.notice = "";
        try {
            this.setData(await this.orm.call("pb.hiring", "careers_save", [
                data.company_id, data.revision, action, action === "restore" ? null : this.values, version,
            ], this.callOptions));
            this.previous = null;
            this.state.invalid = {links: []};
            this.reviewFields(action === "draft" ? "draft" : "");
            this.state.canUndo = this.state.dirty = false;
            if (!this.values.order.includes(this.state.open)) this.state.open = "";
            this.state.error = this.state.sampleError = "";
            this.preview();
            this.state.notice = action === "draft" ? _t("Draft saved.") : _t("The careers page is live.");
        } catch (e) {
            this.state.error = e.data?.message || _t("The page could not be saved. Try again.");
        } finally { this.state.busy = false; }
    }
    async canLeave() {
        if (this.state.busy) return false;
        if (!this.state.dirty) return true;
        if (!this.leaving) {
            this.leaving = new Promise(resolve => {
                this.dialog.add(CareersConfirmation, {
                    title: _t("Unsaved changes"), body: _t("Leave without saving your changes?"),
                    confirmLabel: _t("Leave without saving"), cancelLabel: _t("Stay"),
                    confirm: () => resolve(true),
                    cancel: () => resolve(false),
                }, {onClose: () => resolve(false)});
            }).finally(() => { this.leaving = null; });
        }
        return this.leaving;
    }
    async back() {
        const {from, role} = this.origin;
        if (from === "public") {
            if (await this.canLeave()) { this.state.dirty = false; window.location.assign("/jobs"); }
            return;
        }
        const previous = this.env.config?.breadcrumbs?.at(-2);
        if (previous?.jsId && this.action.restore) return this.action.restore(previous.jsId);
        const stackPosition = "replaceCurrentAction";
        if (from === "studio") return this.action.doAction("pb_hiring.action_pb_hiring_role_studio",
            {stackPosition, additionalContext: {pb_role_id: role, pb_role_step: "places"}});
        if (from === "home" || from === "publish") return this.action.doAction("pb_hiring.action_pb_hiring_hub",
            {stackPosition, additionalContext: from === "publish" ? {pb_role_id: role, pb_publish: true} : {}});
        return this.action.doAction("pb_hiring.action_pb_hiring_setup", {stackPosition});
    }
}
registry.category("actions").add("pb_hiring_careers", CareersEditor);
