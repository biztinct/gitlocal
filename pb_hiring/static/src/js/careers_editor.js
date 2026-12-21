/** @odoo-module **/
import { Component, onWillStart, onWillDestroy, useEffect, useRef, useState } from "@odoo/owl";
import { useSetupAction } from "@web/search/action_hook";
import { router } from "@web/core/browser/router";
import { rpc } from "@web/core/network/rpc";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { ic } from "@pb_import_kit/js/import_icons";

function channels(hex) {
    return [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16));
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
        stats: [_t("Numbers"), _t("Three or four big numbers about your company."), ["items"], _t("Add a number")],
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

export class CareersEditor extends Component {
    static template = "pb_hiring.CareersEditor";
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = useState({ data: null, busy: false, error: "", notice: "", phone: false,
            language: "en", sample: "", sampleError: "", scale: 1, dirty: false, confirm: null, tab: "sections", open: "", style: false,
            chooser: false, flash: "", over: "", canUndo: false });
        this.languages = [["en", "English"], ["vi", "Tiếng Việt"], ["id", "Bahasa Indonesia"]];
        this.colours = [["main", _t("Main colour")], ["button", _t("Button colour")],
            ["background", _t("Background colour")]];
        this.icons = new Map();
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
        this.iframe = useRef("iframe");
        this.origin = this.props.action?.params || {};
        // Scope both calls to the originating website or role. The ORM checks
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
        useEffect((el, phone) => {
            if (!el) return;
            const size = new ResizeObserver(([entry]) => {
                this.state.scale = Math.min(1, entry.contentRect.width / (phone ? 390 : 1280)) || 1;
            });
            size.observe(el);
            return () => size.disconnect();
        }, () => [this.frame.el, this.state.phone]);
        onWillDestroy(() => {
            clearTimeout(this.timer);
            clearTimeout(this.flashTimer);
            cancelAnimationFrame(this.scrollFrame);
            this.generation++;
            this.queued = false;
        });
        onWillStart(() => this.load());
    }
    icon(name) {
        if (!this.icons.has(name)) this.icons.set(name, ic(name, 16));
        return this.icons.get(name);
    }
    get values() { return this.state.data.values; }
    get hidden() { return this.state.data.sections.filter(key => !this.values.order.includes(key)); }
    get styled() { return this.state.data.stylable.filter(key => this.values.styles[key]); }
    get weak() { return contrast(this.values.main, this.values.background) < 4.5; }
    get frameStyle() {
        const scale = this.state.scale;
        return `width:${this.state.phone ? 390 : 1280}px;zoom:${scale};height:${100 / scale}%`;
    }
    changeLanguage(language) { this.state.language = language; this.preview(); }
    preview() {
        clearTimeout(this.timer);
        this.queued = false;
        const generation = ++this.generation;
        this.timer = setTimeout(() => this.refresh(generation), 280);
    }
    async refresh(generation) {
        if (this.loading) { this.queued = true; return; }
        this.loading = true;
        const language = this.state.language;
        try {
            const links = this.values.links.filter(l => l.label.en && l.url.startsWith("https://"));
            const html = await rpc("/hiring/careers/sample", {
                company_id: this.state.data.company_id, language, values: {...this.values, links},
            });
            if (generation !== this.generation) return;
            const doc = new DOMParser().parseFromString(html, "text/html");
            const root = doc.querySelector("[data-careers]");
            if (!root) throw new Error();
            const css = [...doc.querySelectorAll('link[rel="stylesheet"]')]
                .filter(el => new URL(el.getAttribute("href"), location.href).origin === location.origin)
                .map(el => el.outerHTML).join("");
            // No scripts or active controls. The parent can listen for a section
            // click through allow-same-origin without allowing scripts in the frame.
            root.querySelectorAll("script,iframe,object,embed").forEach(el => el.remove());
            root.querySelectorAll("a,button,input,select,textarea,summary,[tabindex]").forEach(el => {
                el.removeAttribute("href");
                el.setAttribute("inert", "");
            });
            const style = "<style>[data-pc-section]{cursor:pointer}[data-pc-section] *{pointer-events:none!important}" +
                "[data-pc-section]:hover{outline:3px solid #5a4bb0;outline-offset:-3px}</style>";
            this.scrollY = this.iframe.el?.contentWindow.scrollY || 0;
            const sample = `<!doctype html><html lang="${language}"><head>${css}${style}</head><body>${root.outerHTML}</body></html>`;
            if (sample === this.state.sample && this.pendingSection) {
                this.highlight(this.pendingSection);
                this.pendingSection = "";
            }
            this.state.sample = sample;
            this.state.sampleError = "";
        } catch (e) {
            if (generation === this.generation) {
                this.state.sampleError = e.data?.message || _t("The preview could not be loaded. Try again.");
            }
        } finally {
            this.loading = false;
            if (this.queued) { this.queued = false; this.refresh(this.generation); }
        }
    }
    sampleReady(ev) {
        const doc = ev.target.contentDocument;
        if (!doc?.querySelector("[data-careers]")) return;
        doc.addEventListener("click", event => {
            event.preventDefault();
            const key = event.target.closest("[data-pc-section]")?.dataset.pcSection;
            if (!this.state.busy && this.values.order.includes(key)) this.openRow(key, true);
        }, true);
        if (this.pendingSection) this.highlight(this.pendingSection);
        else doc.defaultView.scrollTo(0, this.scrollY);
        this.pendingSection = "";
    }
    highlight(key) {
        const section = this.iframe.el?.contentDocument?.querySelector(`[data-pc-section="${key}"]`);
        if (!section) return;
        const win = section.ownerDocument.defaultView;
        win.scrollBy(0, section.getBoundingClientRect().top - 12);
        section.animate([{outline: "5px solid #5a4bb0", outlineOffset: "-5px"},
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
        const close = !fromSample && this.state.open === key;
        Object.assign(this.state, {tab: "sections", open: close ? "" : key, style: false, chooser: false});
        if (!close) {
            if (fromSample) this.reveal(key);
            else this.highlight(key);
        }
    }
    edit(change, key = "") {
        if (this.state.busy) return;
        this.previous = {values: snapshot(this.values), dirty: this.state.dirty, key};
        change();
        Object.assign(this.state, {canUndo: true, dirty: true, notice: "", error: "", confirm: null});
        if (key) { this.pendingSection = key; this.reveal(key); }
        this.preview();
    }
    undo() {
        if (!this.previous || this.state.busy) return;
        const {values, dirty, key} = this.previous;
        this.state.data.values = values;
        this.previous = null;
        Object.assign(this.state, {canUndo: false, dirty, notice: "", error: "", confirm: null});
        if (!values.order.includes(this.state.open)) this.state.open = "";
        this.pendingSection = values.order.includes(key) ? key : "";
        if (this.pendingSection) this.reveal(key);
        this.preview();
    }
    set(obj, field, value) {
        if (obj[field] !== value) this.edit(() => obj[field] = value);
    }
    choose(palette) {
        this.edit(() => this.colours.forEach(([key], i) => this.values[key] = palette[i]));
    }
    fix() { this.set(this.values, "main", nearest(this.values.main, this.values.background)); }
    toggle(key, option) {
        const list = this.values[key];
        this.set(this.values, key, list.includes(option) ? list.filter(v => v !== option) : [...list, option]);
    }
    setStyle(key, field, value) {
        const data = this.state.data;
        const style = {...(this.values.styles[key] || data.style_defaults), [field]: value};
        const own = Object.keys(style).some(k => (k !== "colour" || style.bg === "own") && style[k] !== data.style_defaults[k]);
        this.edit(() => {
            if (own) this.values.styles[key] = style;
            else delete this.values.styles[key];
        });
    }
    resetStyle(key) { this.edit(() => delete this.values.styles[key]); }
    show(key) {
        if (!this.hidden.includes(key)) return;
        const {order} = this.values;
        this.edit(() => order.splice(key === this.state.data.first ? 0 : order.length - 1, 0, key), key);
        this.openRow(key);
    }
    hide(key) {
        if (this.state.data.fixed.includes(key)) return;
        if (this.pendingSection === key) this.pendingSection = "";
        this.set(this.values, "order", this.values.order.filter(k => k !== key));
        if (this.state.open === key) this.state.open = "";
    }
    movable(key) { return key && key !== this.state.data.first && key !== this.state.data.last; }
    moveLabel(key, up) {
        return up ? _t("Move %s up", this.forms[key][0]) : _t("Move %s down", this.forms[key][0]);
    }
    hideLabel(key) { return _t("Hide %s", this.forms[key][0]); }
    move(key, index) {
        const {order} = this.values;
        const from = order.indexOf(key);
        if (from < 0 || from === index || !this.movable(key) || !this.movable(order[index])) return;
        this.edit(() => order.splice(index, 0, order.splice(from, 1)[0]), key);
    }
    startDrag(key, ev) {
        if (ev.button !== 0 || !ev.isPrimary || this.state.busy) return;
        ev.currentTarget.setPointerCapture(ev.pointerId);
        this.drag = {key, id: ev.pointerId};
    }
    dragOver(ev) {
        if (this.drag?.id !== ev.pointerId) return;
        const row = document.elementFromPoint(ev.clientX, ev.clientY)?.closest("[data-row]");
        const key = row?.dataset.row;
        this.state.over = this.movable(key) && this.panel.el.contains(row) ? key : "";
        const shell = this.panel.el.closest(".pbce");
        const bounds = shell.getBoundingClientRect();
        if (ev.clientY < bounds.top + 120) shell.scrollBy(0, -18);
        if (ev.clientY > bounds.bottom - 50) shell.scrollBy(0, 18);
    }
    endDrag(ev) {
        if (this.drag?.id !== ev.pointerId) return;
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
    }
    shift(list, i, delta) {
        if (i + delta < 0 || i + delta >= list.length) return;
        this.edit(() => list.splice(i + delta, 0, list.splice(i, 1)[0]));
    }
    remove(list, i) { this.edit(() => list.splice(i, 1)); }
    async image(obj, key, event) {
        const file = event.target.files[0];
        event.target.value = "";
        if (!file || this.state.busy) return;
        this.state.error = "";
        if (!["image/jpeg", "image/png", "image/webp"].includes(file.type) || file.size > this.state.data.limits.image_bytes) {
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
            if (!Array.isArray(obj) || key < this.state.data.limits.items.gallery) this.set(obj, key, url);
        } catch {
            this.state.error = _t("This picture could not be read. Use a PNG, JPG or WebP file up to 5 MB.");
        } finally { this.state.busy = false; }
    }
    async load() {
        this.state.error = "";
        try { this.state.data = await this.orm.call("pb.hiring", "careers_editor", [], this.callOptions); this.preview(); }
        catch (e) { this.state.error = e.data?.message || _t("The page could not be opened."); }
    }
    async save(action, version = null) {
        if (this.state.busy) return;
        const data = this.state.data;
        this.state.busy = true;
        this.state.error = this.state.notice = "";
        this.state.confirm = null;
        try {
            this.state.data = await this.orm.call("pb.hiring", "careers_save", [
                data.company_id, data.revision, action, action === "restore" ? null : this.values, version,
            ], this.callOptions);
            this.previous = null;
            this.state.canUndo = this.state.dirty = false;
            if (!this.values.order.includes(this.state.open)) this.state.open = "";
            this.state.error = this.state.sampleError = "";
            this.preview();
            this.state.notice = action === "draft" ? _t("Draft saved.") : _t("The careers page is live.");
        } catch (e) {
            this.state.error = e.data?.message || _t("The page could not be saved. Try again.");
        } finally { this.state.busy = false; }
    }
    canLeave() {
        return !this.state.busy && (!this.state.dirty || window.confirm(_t("Leave without saving your changes?")));
    }
    back() {
        const {from, role} = this.origin;
        if (from === "public") {
            if (this.canLeave()) { this.state.dirty = false; window.location.assign("/jobs"); }
            return;
        }
        if (from === "studio") return this.action.doAction("pb_hiring.action_pb_hiring_role_studio",
            {additionalContext: {pb_role_id: role, pb_role_step: "places"}});
        if (from === "home" || from === "publish") return this.action.doAction("pb_hiring.action_pb_hiring_hub",
            {additionalContext: from === "publish" ? {pb_role_id: role, pb_publish: true} : {}});
        return this.action.doAction("pb_hiring.action_pb_hiring_setup");
    }
}
registry.category("actions").add("pb_hiring_careers", CareersEditor);
