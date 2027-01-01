/** @odoo-module **/
import { Component, onWillDestroy, onWillStart, useRef, useState } from "@odoo/owl";
import { ConfirmationDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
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
        this.dialog = useService("dialog");
        this.action = useService("action");
        this.steps = [_t("Files"), _t("Columns"), _t("Draft pay scheme"), _t("Check against your files"), _t("Sign-off")];
        this.reasons = [_t("Not an employee"), _t("Left the company"), _t("A total or note row"), _t("Other")];
        this.top = useRef("top");
        this.state = useState({data: null, busy: false, error: "", dirty: false, edit: {},
            step: 0, leaving: null, reason: "", extra: "", bulk: {}, exclusions: {}, picker: null, notes: {}, trial: null, search: "", query: "", limits: {}, notice: ""});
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
            converted: _t("We found the rule"), waiting: _t("We found a possible rule"), accepted: _t("You agreed"),
            needs: _t("We could not work out the rule"), detail: _t("About the person (name, department…)"), left: _t("Left out"),
        };
        this.payRoles = {
            earning: _t("Adds to pay"), deduction: _t("Taken from pay"), employer_cost: _t("Paid by the employer"),
            net: _t("Net pay"), info: _t("Information only"),
        };
        this.total = _t("Total");
        this.labels.role = c => _t("%s — What does this amount do?", c);
        this.labels.accept = c => _t("%s — Accept this rule", c);
        this.roles = [
            {key: "gross", name: _t("Gross pay")},
            {key: "deductions", name: _t("Total deductions")},
            {key: "net", name: _t("Net pay")},
        ];
        onWillDestroy(() => { this.closed = true; });
        onWillStart(() => this.load("open", {item: this.props.action?.context?.pay_upload || null}));
    }

    get reading() {
        return this.state.data?.reading;
    }

    get available() {
        return this.reading.columns.filter(c => c.use !== "private" && !c.source_sheet);
    }

    get columnRules() {
        const page = this.state.data;
        return Object.fromEntries((page?.draft?.items || []).flatMap(entry => {
            const col = entry.sources?.[page.month];
            return col ? [[col, entry]] : [];
        }));
    }

    showRule(key) {
        this.state.step = 2;
        const el = this.top.el.closest("main").querySelector("#pay-rule-" + key);
        el?.focus();
        el?.scrollIntoView({block:"start"});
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
        return value == null ? "—" : new Intl.NumberFormat((user.lang || "en").replace("_", "-"),
            {maximumFractionDigits: 6}).format(value);
    }

    draftAction(action, key, role) {
        return this.load(action, {token: this.state.data.draft.token, key, role});
    }

    month(key) {
        const [year, month] = key.split("-").map(Number);
        return new Intl.DateTimeFormat((user.lang || "en").replace("_", "-"),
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
        this.state.leaving = null;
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
        this.state.leaving = null;
        this.state.error = "";
    }

    willClear(action, params) {
        const r = this.reading;
        if (!r) return "";
        const lost = [];
        if (action === "read" || action === "sheet") {
            if (r.choiceCount) lost.push(_t("Person choices you made · %s", r.choiceCount));
            if (r.confirmed) lost.push(_t("Your confirmation"));
            if (action === "read" && params.corrections && !Object.keys(params.corrections).length &&
                    Object.keys(r.corrections).length) lost.push(_t("Your saved choices for rows and columns"));
        } else if (action === "match" && r.confirmed && (r.stale || Object.values(params.decisions).includes(null))) {
            lost.push(_t("Your confirmation may need to be made again."));
        } else if (this.state.dirty && action !== "read") {
            lost.push(_t("Your unsaved changes"));
        }
        return lost.length ? [_t("You will lose these choices."), ...lost,
            action === "read" ? _t("Read again?") : _t("Continue?")].join("\n") : "";
    }

    ask(body, confirmLabel = _t("Continue")) {
        return new Promise(resolve => this.dialog.add(ConfirmationDialog, {
            body, confirmLabel, confirm: () => resolve(true), cancel: () => resolve(false),
        }, {onClose: () => resolve(false)}));
    }

    async undo() {
        if (await this.ask(_t("Undo your unsaved changes?"))) this.reset();
    }

    go(step) {
        const el = this.top.el?.closest("main").querySelector("#pay-step-" + step);
        if (el) {
            this.state.step = step;
            el.focus();
            el.scrollIntoView({block: "start"});
        }
    }

    get progress() {
        const months = this.state.data?.replay?.months || [];
        return months.reduce((a, m) => ({checked: a.checked + m.checked, total: a.total + m.total}),
            {checked: 0, total: 0});
    }

    rule(entry) {
        if (entry.constant != null) return _t("%s for everyone", this.amount(entry.constant));
        if (entry.periods?.length > 1) {
            return entry.periods.map((p, index) => {
                if (index) return _t("%s from %s", p.words, this.month(p.month));
                const [y,m] = entry.periods[1].month.split("-").map(Number);
                return _t("%s until %s", p.words, this.month((m === 1 ? y-1 : y) + "-" + (m === 1 ? 12 : m-1)));
            }).join(", ");
        }
        return entry.words;
    }

    async sign() {
        const data = this.state.data;
        const again = !!data.draft.signed;
        const label = again ? _t("Sign off again") : _t("Sign off this pay scheme");
        if (await this.ask(_t("We will save one new draft pay scheme with the latest rates. We will leave earlier schemes, people and pay runs alone. Your team decides when to switch it on."), label)) {
            await this.load(again ? "sign_again" : "sign", {token:data.draft.token, run:data.replay.id});
        }
    }

    openScheme() {
        return this.action.doAction({type:"ir.actions.client", tag:"pb_formula_studio",
            params:{config_id:this.state.data.draft.signed.id, open_settings:1}});
    }

    async replay(action, params = {}) {
        const s = this.state;
        if (s.busy) return;
        s.busy = true;
        s.error = s.notice = "";
        s.trial = null;
        let offset = params.offset || 0;
        let matched = 0;
        let failed = false;
        let stalled = 0;
        try {
            while (!this.closed) {
                const data = s.data;
                const response = await this.orm.call("pb.cs.plan", "pay_review", [], {
                    item: data.item, revision: data.revision, token: data.draft.token,
                    run: data.replay?.id, action, ...params, offset,
                });
                if (this.closed) return;
                data.draft = response.draft;
                const r = response.replay;
                if (r.lost) {
                    if (!await this.ask(_t("We cannot keep %s notes because the person, month or file amounts changed. Remove these notes and check again?", r.lost))) break;
                    params = {run:r.id, discard:r.lost};
                    continue;
                }
                if (action === "try_fix") {
                    const t = r.trial;
                    matched += t.matched;
                    failed ||= t.failed;
                    stalled = t.next === offset ? stalled + 1 : 0;
                    if (stalled > 1) throw new Error();
                    offset = t.next;
                    s.trial = {id: params.cause, matched, failed, checked: offset, total: t.total};
                    if (offset >= t.total) break;
                } else {
                    const previous = this.progress.checked;
                    data.replay = r;
                    stalled = !r.done && !r.grouping && previous === this.progress.checked ? stalled + 1 : 0;
                    if (stalled > 1) throw new Error();
                    if (r.restarted) s.notice = _t("The draft changed. We started the check again.");
                    if (action === "use_fix" || ["restore", "exclude", "recheck"].includes(action) && !r.done) {
                        action = "replay";
                        params = {};
                        offset = 0;
                    } else if (action !== "replay" || r.done) break;
                }
            }
        } catch (error) {
            s.error = error.data?.message || _t("The check stopped. Choose Continue to pick up where you left off.");
            this.top.el?.focus();
        } finally {
            s.busy = false;
        }
    }

    leave(row) {
        this.state.picker = null;
        this.state.leaving = row;
        this.state.reason = this.reasons[0];
        this.state.extra = "";
    }

    saveLeave(row) {
        const note = this.state.reason === this.reasons[3] ? this.state.extra.trim() : this.state.reason;
        if (note) return this.load("match", {decisions:{[row]:0}, note});
    }

    async load(action, params = {}) {
        const s = this.state;
        if (s.busy) return;
        const warning = this.willClear(action, params);
        if (warning && !await this.ask(warning)) return;
        s.busy = true;
        s.error = s.notice = "";
        s.trial = null;
        s.notes = {};
        try {
            const args = {item: s.data?.item, revision: s.data?.revision, action, ...params};
            s.data = await this.orm.call("pb.cs.plan", "pay_review", [], args);
            if (action !== "match") { s.limits = {}; s.search = ""; }
            this.reset();
            if (action === "read" || action === "sheet") s.notice = _t("We read the file again. Check the result below.");
            if (action === "confirm") s.notice = s.data.draft.ready
                ? _t("Checked. You can build a draft pay scheme now.") : _t("Checked. Match a person to build a draft.");
            if (action === "match") s.notice = _t("We updated the matches.");
        } catch (error) {
            s.error = error.data?.message || _t("We could not open the file. Try again.");
        } finally {
            s.busy = false;
            if (!s.error && s.data?.replay?.id && !s.data.replay.done && !s.data.replay.stale) {
                this.replay("replay");
            }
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
