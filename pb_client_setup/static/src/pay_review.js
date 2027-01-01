/** @odoo-module **/
import { Component, onWillStart, useRef, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { user } from "@web/core/user";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { gsIcon } from "@pb_guided_studio/js/icons";

export class PayReview extends Component {
    static template = "pb_client_setup.PayReview";
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        this.icon = gsIcon;
        this.top = useRef("top");
        this.state = useState({data: null, busy: false, error: "", dirty: false, edit: {},
            picker: null, search: "", query: "", limits: {}, notice: ""});
        this.labels = {
            include: n => _t("Row %s — This is a person", n),
            exclude: n => _t("Row %s — Not a person", n),
            pick: n => _t("Row %s — Pick the person", n),
            same: n => _t("Row %s — Yes, same person", n),
            leave: n => _t("Row %s — Leave this row out", n),
            undo: n => _t("Row %s — Undo choice", n),
            find: n => _t("Row %s — Find a name or staff number", n),
            use: c => _t("Column %s — Use as", c),
            rename: c => _t("Column %s — Rename", c),
            format: c => _t("Column %s — Number format", c),
            decimal: c => _t("Column %s — Decimal mark", c),
        };
        this.status = {
            converted: _t("Converted"), waiting: _t("Suggestion waiting"), accepted: _t("Accepted suggestion"),
            needs: _t("Needs a rule"), detail: _t("Person detail"), left: _t("Left out"),
        };
        this.payRoles = {
            earning: _t("Adds to pay"), deduction: _t("Taken off pay"), employer_cost: _t("Employer cost"),
            net: _t("Net pay"), info: _t("Information only"),
        };
        this.labels.role = c => _t("%s — What does this amount do?", c);
        this.labels.accept = c => _t("%s — Accept this rule", c);
        this.roles = [
            {key: "gross", name: _t("Gross pay")},
            {key: "deductions", name: _t("Total deductions")},
            {key: "net", name: _t("Net pay")},
        ];
        onWillStart(() => this.load("open", {item: this.props.action?.context?.pay_upload || null}));
    }

    get reading() {
        return this.state.data?.reading;
    }

    get available() {
        return this.reading.columns.filter(c => c.use !== "private" && !c.source_sheet);
    }

    get pairs() {
        const q = this.state.search.trim().toLowerCase();
        return this.reading.pairs.filter(p => [p.name, p.staff, p.employee.name, p.employee.staff]
            .join(" ").toLowerCase().includes(q));
    }

    get headline() {
        return this.roles.map(r => ({name: r.name, column: this.reading.columns.find(
            c => c.use === "pay" && c.column === this.reading.totals[r.key])})).filter(r => r.column);
    }

    amount(value) {
        return value == null ? "—" : new Intl.NumberFormat(user.lang || "en",
            {maximumFractionDigits: 6}).format(value);
    }

    draftAction(action, key, role) {
        return this.load(action, {token: this.state.data.draft.token, key, role});
    }

    month(key) {
        const [year, month] = key.split("-").map(Number);
        return new Intl.DateTimeFormat(user.lang || "en",
            {year: "numeric", month: "long"}).format(new Date(year, month - 1, 1));
    }

    suggestion(s) {
        const rate = this.amount(s.rate * 100);
        const base = s.columns[0];
        let text;
        if (s.kind === "constant") text = _t("Same amount for everyone · %s", this.amount(s.value));
        else if (s.kind === "equal") text = _t("Same as %s", base);
        else if (s.kind === "sum") {
            text = s.columns.map((c, i) => (s.signs[i] < 0 ? " − " : i ? " + " : "") + c).join("");
        } else if (s.kind === "cap") text = _t("%s of %s, using at most %s", rate + "%", base, this.amount(s.cap));
        else if (s.kind === "floor") text = _t("%s of the part of %s above %s", rate + "%", base, this.amount(s.floor));
        else text = _t("%s of %s", rate + "%", base);
        if (s.rounding) {
            const how = {nearest: _t("Rounded to the nearest"), up: _t("Rounded up to"), down: _t("Rounded down to")};
            text += " · " + how[s.rounding.mode] + " " + this.amount(s.rounding.unit);
        }
        return text;
    }

    difference(c) {
        const delta = c.sum - c.file.value;
        const rows = c.file.rows.join(", ");
        if (Math.abs(delta) < 0.000001) return _t("Same as the file’s total on row %s", rows);
        return delta < 0 ? _t("%s less than the file’s total on row %s", this.amount(-delta), rows)
            : _t("%s more than the file’s total on row %s", this.amount(delta), rows);
    }

    employee(e) {
        return [e.name, e.staff, e.department, e.job, e.archived && _t("Left the company")].filter(Boolean).join(" · ");
    }

    pick(p) {
        this.state.query = "";
        this.state.picker = p.row;
    }

    confirmReading() {
        if (this.state.dirty || this.reading.conflicts.length) {
            this.state.error = this.state.dirty ? _t("Read again to save your choices.") : _t("Check the different names before you confirm.");
            this.top.el?.focus();
            return;
        }
        return this.load("confirm");
    }

    get choices() {
        const query = this.state.query.trim().toLowerCase();
        return this.reading.missing.filter(e =>
            this.employee(e).toLowerCase().includes(query));
    }

    shown(key, rows) {
        return rows.slice(0, this.state.limits[key] || 50);
    }

    more(key) {
        this.state.limits[key] = (this.state.limits[key] || 50) + 100;
    }

    reset() {
        const r = this.reading;
        const edit = JSON.parse(JSON.stringify(r?.corrections || {}));
        for (const key of ["columns", "rows", "totals"]) edit[key] ||= {};
        this.state.edit = edit;
        this.state.headings = (r?.headings || []).join(", ");
        this.state.names = [r?.names || ""].flat().join(", ");
        this.state.dirty = false;
        this.state.picker = null;
        this.state.error = "";
    }

    async load(action, params = {}) {
        const s = this.state;
        if (s.busy) return;
        s.busy = true;
        s.error = s.notice = "";
        try {
            const args = {item: s.data?.item, revision: s.data?.revision, action, ...params};
            s.data = await this.orm.call("pb.cs.plan", "pay_review", [], args);
            if (action !== "match") { s.limits = {}; s.search = ""; }
            this.reset();
            if (action === "read" || action === "sheet") s.notice = _t("We read the file again. Check the result below.");
            if (action === "match") s.notice = _t("We updated the matches.");
        } catch (error) {
            s.error = error.data?.message || _t("We could not open the file. Try again.");
        } finally {
            s.busy = false;
            if (s.error || ["open", "sheet", "read"].includes(action)) this.top.el?.focus();
        }
    }

    mark() {
        this.state.dirty = true;
        this.state.notice = "";
    }

    change(field, value) {
        this.mark();
        if (value) this.state.edit[field] = value;
        else delete this.state.edit[field];
    }

    list(field, input) {
        const values = input.trim().split(/[\s,]+/).filter(Boolean);
        this.change(field, values.length ? (field === "heading_rows" ? values.map(Number)
            : values.map(v => v.toUpperCase())) : null);
    }

    row(number, person, checked) {
        this.mark();
        const rows = this.state.edit.rows;
        if (checked) rows[number] = {person};
        else delete rows[number];
    }

    column(c, field, value) {
        this.mark();
        const columns = this.state.edit.columns;
        const spec = columns[c.column] ||= {};
        if (value) spec[field] = value;
        else delete spec[field];
        if (field === "use" && value !== "pay") {
            delete spec.number_format;
            delete spec.decimal_mark;
        }
        if (spec.number_format) spec.use = "pay";
        if (spec.label && !spec.use) spec.use = c.use;
        if (!Object.keys(spec).length) delete columns[c.column];
    }

    total(role, value) {
        this.mark();
        const totals = this.state.edit.totals;
        if (value === "auto") delete totals[role];
        else totals[role] = value || null;
    }

    read() {
        const changes = JSON.parse(JSON.stringify(this.state.edit));
        for (const key of ["columns", "rows", "totals"]) {
            if (!Object.keys(changes[key]).length) delete changes[key];
        }
        return this.load("read", {corrections: changes});
    }

    decide(row, employee) {
        return this.load("match", {decisions: {[row]: employee}});
    }
}
registry.category("actions").add("pb_client_setup.pay_review", PayReview);
