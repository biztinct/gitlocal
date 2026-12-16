/** @odoo-module **/
import { Component, useState, useRef, onPatched } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { ic } from "@pb_import_kit/js/import_icons";

export class CandidateApplications extends Component {
    static template = "pb_hiring.CandidateApplications";
    static props = { candidate: Object, open: Function, changed: Function };

    setup() {
        this.orm = useService("orm");
        this.ic = ic;
        this.state = useState({ mode: "", busy: false, error: "", keep: 0,
            ids: [], confirmed: [], choices: {} });
        this.labels = { phone: _t("Phone"), location: _t("Location"), linkedin: _t("LinkedIn"),
            portfolio: _t("Portfolio"), pay: _t("Expected pay"), notice: _t("Notice period") };
        const heading = useRef("heading");
        const error = useRef("error");
        onPatched(() => {
            if (this.focusNext) {
                (error.el || heading.el)?.focus();
                this.focusNext = false;
            }
        });
    }

    get data() { return this.props.candidate.applications; }
    get available() { return this.data.rows.filter((r) => !r.merged); }
    get kept() { return this.available.find((r) => r.id === this.state.keep); }
    get selected() { return this.available.filter((r) => this.state.ids.includes(r.id)); }
    get differentAgencies() {
        return new Set([this.kept, ...this.selected].filter((r) => r && r.agency).map((r) => r.agency)).size > 1;
    }

    get conflicts() {
        const fields = [];
        for (const [key, label] of Object.entries(this.labels)) {
            const options = new Map();
            for (const row of [this.kept, ...this.selected]) {
                const value = row.values[key];
                if (value && !options.has(value)) { options.set(value, { id: row.id, value }); }
            }
            if (options.size > 1) { fields.push({ key, label, options: [...options.values()] }); }
        }
        return fields;
    }

    get ready() {
        const s = this.state;
        return s.ids.length && s.ids.length < 25 && !s.busy
            && this.selected.every((r) => !r.contact || r.role_id === this.kept.role_id || s.confirmed.includes(r.id))
            && this.conflicts.every((f) => s.choices[f.key]);
    }

    panel(mode) {
        this.state.mode = mode;
        this.state.error = "";
        this.focusNext = true;
        if (mode === "merge") { this.choose(this.data.suggested); }
    }

    choose(id) {
        this.state.keep = id;
        this.state.ids = this.available.filter((r) => r.id !== id && r.role_id === this.kept.role_id)
            .slice(0, 24).map((r) => r.id);
        this.state.choices = {};
        this.state.confirmed = [];
    }

    tick(key, id) {
        const list = this.state[key];
        this.state[key] = list.includes(id) ? list.filter((i) => i !== id) : [...list, id];
        if (key === "ids") {
            this.state.choices = {};
            this.state.confirmed = this.state.confirmed.filter((i) => this.state.ids.includes(i));
        }
    }

    handleKey(event) {
        if (event.key === "Escape" && this.state.mode && !this.state.busy) {
            event.preventDefault();
            this.panel("");
        }
    }

    link(row, undo) {
        return this.save("same_person", { applicant_id: this.props.candidate.id, other_id: row.id, undo });
    }

    merge() {
        if (!this.ready) { return; }
        const { keep, ids, confirmed, choices } = this.state;
        return this.save("merge_applications", { keep, ids, acknowledged: confirmed, choices });
    }

    undo() { return this.save("take_apart", { keep: this.props.candidate.id }); }

    async save(verb, payload) {
        if (this.state.busy) { return; }
        this.state.busy = true;
        this.state.error = "";
        try {
            const result = await this.orm.call("pb.hiring", "act", [verb, payload]);
            const row = this.data.rows.find((r) => r.id === (result.id || this.props.candidate.id));
            await this.props.changed(row, result.note);
        } catch (error) {
            this.state.error = error.data?.message || _t("Please open the applications again and try once more.");
            this.focusNext = true;
        } finally {
            this.state.busy = false;
        }
    }
}
