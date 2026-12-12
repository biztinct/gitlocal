/** @odoo-module **/
/**
 * SETTINGSFLOW P6 — GsListEditor: a list whose rows are edited in place.
 *
 * The screen owns the rows and the saving; this part owns the look and the
 * keyboard. One cell is saved at a time, the moment it changes (a text or
 * number cell when it is left or Enter is pressed, a choice or a switch at
 * once). Configure it with columns:
 *
 *   { key, label, type: "text" | "number" | "date" | "select" | "switch" | "static",
 *     options?: [{value, label}] | (row) => [{value, label}],   // select
 *     readonly?: (row) => false | "words shown instead",        // one row's cell is not editable
 *     ask?: (row, value) => null | {title, line, ok},            // asks first (e.g. switching off)
 *     show?: (row) => "words",                                    // static cells
 *     placeholder?, min?, suffix?, width?,
 *     optional?: true }                                           // P7a: a text or date cell may be left empty
 *
 * A "date" cell (P7a) is the browser's own date picker; its value is "YYYY-MM-DD".
 *
 * and the screen's answers:
 *   onSave(row, key, value) -> true | false | "the server's plain message"
 *   onAdd(text) -> true | false | "message"        (optional: the "Add …" row; Enter adds)
 *   onRemove(row) -> …, removeAsk(row) -> {title, line, ok}   (optional: archive, always asked first)
 *   onMore() -> Promise                             (optional: the next page; "Show more" while rows < total)
 *   confirm(spec) -> Promise<boolean>               (the shell's studio.confirm)
 *   onOpen(row), openLabel, openRow                 (P7b, optional: a row opens a side panel — a trailing
 *                                                    button on each row, and a click on the row's words;
 *                                                    `openRow` = the key of the row whose panel is open)
 *
 * `readonly` draws every row as words (a reader without the right to change
 * them). The list scrolls sideways inside its card on a narrow screen, never
 * the page. Pages are GS_LIST_PAGE rows long.
 */
import { Component, useState } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { gsIcon } from "./icons";

/** Rows per page ("Show more" asks for the next page). */
export const GS_LIST_PAGE = 50;

/**
 * A typed number: digits with at most one "." before the decimals, and a leading "-". Anything else ("40,5",
 * "1.000.000", "5 500 000", "12abc") is NaN, so it is refused in plain words and never saved as another number;
 * an empty box is 0. Number boxes are text boxes (inputmode "decimal") read with this: a browser number box
 * reports such text as "" (read as 0) or silently drops the characters it cannot use ("40,5" -> 405).
 */
export function gsParseNumber(raw) {
    const text = String(raw ?? "").trim();
    if (!text) return 0;
    return /^-?(?:\d+(?:\.\d*)?|\.\d+)$/.test(text) ? Number(text) : NaN;
}

const WIDTH = { text: "minmax(140px,2fr)", select: "minmax(130px,1.2fr)", number: "96px", static: "minmax(72px,.8fr)", switch: "60px",
    date: "minmax(132px,.9fr)" };

export class GsListEditor extends Component {
    static template = "pb_guided_studio.ListEditor";
    static props = ["label","columns","rows","onSave","onAdd?","addLabel?","total?","onMore?","readonly?","empty?",
        "onRemove?","removeAsk?","removeLabel?","confirm?","isOff?","rowKey?",
        "onOpen?","openLabel?","openRow?"];
    icon = gsIcon;

    setup() {
        this.state = useState({ errors: {}, saved: null, busy: null, add: "", addError: "", adding: false, more: false });
    }

    get cols() { return this.props.columns; }
    get grid() {
        const widths = this.cols.map((c) => c.width || WIDTH[c.type] || WIDTH.text);
        if (this.props.onRemove && !this.props.readonly) widths.push("40px");
        if (this.props.onOpen) widths.push("40px");
        return `--pbgs-lst-cols:${widths.join(" ")}`;
    }
    key(row) { return row[this.props.rowKey || "id"]; }
    cell(row, col) { return `${this.key(row)}:${col.key}`; }
    error(row, col) { return this.state.errors[this.cell(row, col)] || ""; }
    isSaved(row, col) { return this.state.saved === this.cell(row, col); }
    options(row, col) { return typeof col.options === "function" ? col.options(row) : (col.options || []); }
    locked(row, col) {
        if (this.props.readonly || col.type === "static") return true;
        return col.readonly ? col.readonly(row) : false;
    }
    lockText(row, col) {
        const why = col.readonly && col.readonly(row);
        return typeof why === "string" ? why : "";
    }
    text(row, col) {
        const value = row[col.key];
        if (col.show) return col.show(row);
        if (col.type === "switch") return value ? _t("On") : _t("Off");
        if (col.type === "select") {
            const hit = this.options(row, col).find((o) => String(o.value) === String(value));
            return hit ? hit.label : "";
        }
        return value === null || value === undefined || value === false ? "" : String(value);
    }
    shown(row, col) {
        const value = row[col.key];
        return value === null || value === undefined || value === false ? "" : String(value);
    }
    picked(row, col, option) { return String(option.value) === this.shown(row, col); }
    rowError(row) { return this.state.errors[`${this.key(row)}:`] || ""; }
    get emptyWords() { return this.props.empty || _t("Nothing here yet."); }
    cellLabel(row, col) { return `${col.label}: ${row[this.cols[0].key] || ""}`; }
    off(row) { return this.props.isOff ? this.props.isOff(row) : false; }
    get more() { return Boolean(this.props.onMore) && (this.props.total || 0) > this.props.rows.length; }
    get moreLabel() { return _t("Show more (%s left)", (this.props.total || 0) - this.props.rows.length); }

    async save(row, col, value, el = null) {
        const id = this.cell(row, col);
        if (col.ask) {
            const spec = col.ask(row, value);
            if (spec && this.props.confirm && !(await this.props.confirm({ safe: "cancel", ...spec }))) {
                if (el) el.value = this.shown(row, col);
                return;
            }
        }
        delete this.state.errors[id];
        this.state.busy = id;
        let answer;
        try {
            answer = await this.props.onSave(row, col.key, value);
        } finally {
            if (this.state.busy === id) this.state.busy = null;
        }
        if (answer === true || answer === undefined) {
            this.state.saved = id;
            clearTimeout(this.savedTimer);
            this.savedTimer = setTimeout(() => { if (this.state.saved === id) this.state.saved = null; }, 2400);
            return;
        }
        if (typeof answer === "string" && answer) this.state.errors[id] = answer;
        if (el && el.isConnected) el.value = this.shown(row, col);
    }
    onChange(row, col, ev) {
        const el = ev.target;
        let value = el.value;
        if (col.type === "text" || col.type === "date") {
            value = value.trim();
            if (!value && !col.optional) {
                this.state.errors[this.cell(row, col)] = col.type === "date" ? _t("Choose a date.") : _t("This cannot be empty.");
                el.value = this.shown(row, col);
                return;
            }
        } else if (col.type === "number") {
            // a typo ("40,5", "1.000.000") is refused, never saved as 0 or as another number (gsParseNumber)
            value = gsParseNumber(value);
            if (!Number.isFinite(value) || (col.min !== undefined && value < col.min)) {
                this.state.errors[this.cell(row, col)] = _t("Type a number, %s or more.", col.min ?? 0);
                el.value = this.shown(row, col);
                return;
            }
        }
        if (String(value) === this.shown(row, col)) return;
        return this.save(row, col, value, el);
    }
    onKey(row, col, ev) {
        if (ev.key === "Enter" && ev.target.tagName === "INPUT") {
            ev.preventDefault();
            ev.target.blur();
        } else if (ev.key === "Escape" && ev.target.tagName === "INPUT") {
            ev.target.value = this.shown(row, col);
            delete this.state.errors[this.cell(row, col)];
        }
    }
    toggle(row, col) { return this.save(row, col, !row[col.key]); }

    async remove(row) {
        const spec = this.props.removeAsk ? this.props.removeAsk(row) : null;
        if (!this.props.confirm || !(await this.props.confirm({ safe: "cancel", ...(spec || {}) }))) return;
        const answer = await this.props.onRemove(row);
        if (typeof answer === "string" && answer) this.state.errors[`${this.key(row)}:`] = answer;
    }
    // ---- P7b: a row that opens a side panel (GsRowPanel)
    openTitle(row) { return `${this.props.openLabel || ""}: ${row[this.cols[0].key] || ""}`; }
    isOpen(row) { return this.props.openRow !== undefined && this.props.openRow !== null && this.props.openRow === this.key(row); }
    /** A click on the row's words (not on a box, a choice or a button) opens it too. */
    rowClick(row, ev) {
        if (!this.props.onOpen || ev.target.closest("input, select, textarea, button, a, label")) return;
        this.props.onOpen(row);
    }
    removeTitle(row) { return this.props.removeLabel ? `${this.props.removeLabel}: ${row[this.cols[0].key] || ""}` : ""; }

    onAddInput(ev) {
        this.state.add = ev.target.value;
        this.state.addError = "";
    }
    onAddKey(ev) {
        if (ev.key === "Enter") {
            ev.preventDefault();
            this.add();
        }
    }
    async add() {
        const text = this.state.add.trim();
        if (!text || this.state.adding) return;
        this.state.adding = true;
        let answer;
        try {
            answer = await this.props.onAdd(text);
        } finally {
            this.state.adding = false;
        }
        if (answer === true || answer === undefined) {
            this.state.add = "";
        } else if (typeof answer === "string") {
            this.state.addError = answer;
        }
    }
    async showMore() {
        if (this.state.more) return;
        this.state.more = true;
        try {
            await this.props.onMore();
        } finally {
            this.state.more = false;
        }
    }
}
