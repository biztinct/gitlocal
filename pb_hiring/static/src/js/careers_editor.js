/** @odoo-module **/
import { Component, onWillStart, useState } from "@odoo/owl";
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
function ink(bg) {
    return contrast("#000000", bg) > contrast("#ffffff", bg) ? "#000000" : "#ffffff";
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

export class CareersEditor extends Component {
    static template = "pb_hiring.CareersEditor";
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = useState({ data: null, busy: false, error: "", notice: "", phone: false,
            language: "en", dirty: false, confirm: null });
        this.languages = [["en", "English"], ["vi", "Tiếng Việt"], ["id", "Bahasa Indonesia"]];
        this.colours = [["main", _t("Main colour")], ["button", _t("Button colour")],
            ["background", _t("Background")]];
        this.images = [["logo", _t("Logo")], ["banner", _t("Banner photo")], ["photo", _t("About us photo")]];
        this.words = [["heading", _t("Heading"), 120], ["line", _t("One line under the heading"), 250],
            ["about", _t("About us"), 1200]];
        this.facts = { place: _t("Place"), team: _t("Team"), type: _t("Job type"), date: _t("Date") };
        this.filters = { search: _t("Search"), ...this.facts };
        this.sets = [_t("Iris"), _t("Ocean"), _t("Harvest"), _t("Berry"), _t("Clay"), _t("Midnight")];
        this.examples = [
            { title: _t("Shop assistant"), team: _t("Sales"), type: _t("Full time"), place: _t("City centre"), date: _t("Today") },
            { title: _t("Designer"), team: _t("Design"), type: _t("Part time"), place: _t("Anywhere"), date: _t("Yesterday") },
        ];
        onWillStart(() => this.load());
    }
    icon(name) { return ic(name, 16); }
    get values() { return this.state.data.values; }
    get weak() { return contrast(this.values.main, this.values.background) < 4.5; }
    get sampleStyle() {
        const v = this.values;
        const radius = { square: 0, soft: 12, round: 28 }[v.corners];
        return `--pc-bg:${v.background};--pc-main:${v.main};--pc-button:${v.button};--pc-radius:${radius}px;` +
            `--pc-font:PBC${v.font};--pc-ink:${ink(v.background)};--pc-on-button:${ink(v.button)}`;
    }
    local(words) { return words[this.state.language] || words.en || ""; }
    mark() { this.state.dirty = true; this.state.notice = ""; this.state.confirm = null; }
    choose(palette) {
        this.colours.forEach(([key], index) => { this.values[key] = palette[index]; });
        this.mark();
    }
    fix() { this.values.main = nearest(this.values.main, this.values.background); this.mark(); }
    toggle(key, option) {
        const list = this.values[key];
        this.values[key] = list.includes(option) ? list.filter(v => v !== option) : [...list, option];
        this.mark();
    }
    addLink() { this.values.links.push({label: {}, url: ""}); this.mark(); }
    removeLink(i) { this.values.links.splice(i, 1); this.mark(); }
    clearImage(key) { this.values[key] = ""; this.mark(); }
    async image(key, event) {
        const file = event.target.files[0];
        event.target.value = "";
        if (!file) return;
        this.state.error = "";
        if (!["image/jpeg", "image/png", "image/webp"].includes(file.type) || file.size > 5 * 1024 * 1024) {
            this.state.error = _t("Choose a PNG, JPG or WebP image up to 5 MB.");
            return;
        }
        this.state.busy = true;
        try {
            const reader = new FileReader();
            this.values[key] = await new Promise((resolve, reject) => {
                reader.onload = () => resolve(reader.result);
                reader.onerror = reject;
                reader.readAsDataURL(file);
            });
            this.mark();
        } catch {
            this.state.error = _t("This photo could not be read. Choose another one.");
        } finally { this.state.busy = false; }
    }
    async load() {
        this.state.error = "";
        try { this.state.data = await this.orm.call("pb.hiring", "careers_editor", []); }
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
            ]);
            this.state.dirty = false;
            this.state.notice = action === "draft" ? _t("Draft saved.") : _t("The careers page is live.");
        } catch (e) {
            this.state.error = e.data?.message || _t("The page could not be saved. Try again.");
        } finally { this.state.busy = false; }
    }
    back() { this.action.doAction("pb_hiring.action_pb_hiring_setup"); }
}
registry.category("actions").add("pb_hiring_careers", CareersEditor);
