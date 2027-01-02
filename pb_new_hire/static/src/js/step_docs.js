/** @odoo-module **/
/**
 * Step 5 — Details and documents (NEWHIRE P3a).
 *
 * The hero: flipping one row between "Ask <first name>" and "I have it". The
 * row opens its own little form or file drop, the right panel's "Who does
 * what" bar slides, and Payroll-ready tells the truth about the bank account.
 *
 * The list is the server's (`details_options`): which items this country of
 * work needs, whether the new person can be asked for each one on My
 * Payobook, and whether it may be left out. A choice that is not possible is
 * shown, disabled, with its reason (tooltip and sub-line) — never hidden.
 *
 * Files live in component memory only (`nh.files`), never in sessionStorage:
 * after a reload the rows that had one say "Add the file again".
 */
import { Component, onMounted, onWillUnmount, useRef, useState } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { formatFloat } from "@web/core/utils/numbers";
import { MODEL, icon, errorText, fmtDay, docItemsOf, docChoiceOf, docGapOf, haveValueOf, docTallyOf,
         docAskedOf, docFieldsOf, bankFormatOf, FILE_MIMES, FILE_MAX, FILES_MAX } from "./studio_util";

/** P7: a typed code as the bank check stores it, while typing. */
function shapeCode(fmt, raw) {
    const text = String(raw || "");
    if (fmt === "ifsc" || fmt === "swift") {
        return text.replace(/[\s.\-/]/g, "").toUpperCase();
    }
    if (fmt === "bsb") {
        const digits = text.replace(/\D/g, "").slice(0, 6);
        return digits.length > 3 ? `${digits.slice(0, 3)}-${digits.slice(3)}` : digits;
    }
    if (fmt === "digits") {
        return text.replace(/\D/g, "");
    }
    return text;
}
/** P7: the same check the server makes (the sentences are the server's). */
function codeOk(f, value) {
    if (f.fmt === "ifsc") {
        return /^[A-Z]{4}0[A-Z0-9]{6}$/.test(value);
    }
    if (f.fmt === "bsb") {
        return /^\d{3}-\d{3}$/.test(value);
    }
    if (f.fmt === "swift") {
        return /^[A-Z]{6}[A-Z0-9]{2}([A-Z0-9]{3})?$/.test(value);
    }
    return new RegExp(`^\\d{${f.length}}$`).test(value);
}

const FOCUSABLE = 'button:not([disabled]), input:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])';
let SEQ = 0;

/** The 480 px slide-over (cloned from the Workforce setup studio's, WS14):
 *  Esc and the scrim close it, focus starts on the panel and Tab wraps. */
export class NhDrawer extends Component {
    static template = "pb_new_hire.Drawer";
    static props = { title: String, subtitle: { type: String, optional: true }, onClose: Function, slots: Object };

    setup() {
        this.icon = icon;
        this.panel = useRef("panel");
        this.titleId = `pbnh-drawer-t-${++SEQ}`;
        onMounted(() => this.panel.el?.focus({ preventScroll: true }));
    }
    onScrim(ev) {
        if (ev.target === ev.currentTarget) {
            this.props.onClose();
        }
    }
    onKey(ev) {
        if (ev.key === "Escape") {
            ev.preventDefault();
            ev.stopPropagation();
            this.props.onClose();
            return;
        }
        if (ev.key !== "Tab") {
            return;
        }
        const items = [...this.panel.el.querySelectorAll(FOCUSABLE)].filter((n) => n.offsetParent !== null);
        if (!items.length) {
            return;
        }
        const first = items[0];
        const last = items[items.length - 1];
        if (ev.shiftKey && document.activeElement === first) {
            ev.preventDefault();
            last.focus();
        } else if (!ev.shiftKey && document.activeElement === last) {
            ev.preventDefault();
            first.focus();
        }
    }
}

export class StepDocs extends Component {
    static template = "pb_new_hire.StepDocs";
    static components = { NhDrawer };
    static props = { api: Object };

    setup() {
        this.icon = icon;
        this.nh = useState(this.props.api.nh);
        this.ui = useState({ drag: "", fileErr: {}, editor: null, editorBusy: false, editorErr: "", adding: "",
                             bankErr: {}, bankAuto: {} });
        this.root = useRef("root");
        onWillUnmount(() => { this.ui.editor = null; });
    }

    get api() { return this.props.api; }
    get d() { return this.nh.draft; }
    get first() { return this.api.first; }
    get docs() { return this.nh.docs; }
    get loading() { return this.d.payroll_country && !this.docs; }
    get items() { return docItemsOf(this.nh); }
    get details() { return this.items.filter((i) => i.group === "details"); }
    get papers() { return this.items.filter((i) => i.group === "papers"); }
    get country() { return (this.docs && this.docs.country_name) || this.api.countryName; }
    get heading() { return _t("Who fills in the rest?"); }
    get intro() {
        return _t("For each item, choose whether you have it now or %s should give it. Anything you ask for goes into one welcome link that works on a phone.", this.first);
    }
    get papersTitle() { return _t("Papers for %s", this.country); }
    get detailsSub() { return _t("What %s gives is checked by HR before it is saved.", this.first); }
    err(field) { return this.nh.fieldErr[field] || ""; }

    // ------------------------------------------------------------ choices
    choice(item) { return docChoiceOf(this.nh, item); }
    options(item) {
        const skip = { key: "skip", label: _t("Not needed"), on: item.can_skip,
                       why: item.can_skip ? "" : _t("Needed before the first pay, so it cannot be left out.") };
        if (item.received) {
            // P4: the candidate sent it through Hiring — only what is still open
            if (item.can_hiring) {
                return [
                    { key: "hiring", label: _t("Use the Hiring paper"), on: true, why: "" },
                    { key: "ask", label: _t("Ask %s", this.first), on: item.can_ask, why: item.ask_why_not },
                    { key: "have", label: _t("I have it"), on: item.can_have, why: "" },
                ];
            }
            if (item.key === "bank") {
                // P5a: nothing here reads bank papers — the paper is filed on
                // the record; the account itself is asked or typed
                return [
                    { key: "ask", label: _t("Ask %s", this.first), on: item.can_ask, why: item.ask_why_not },
                    { key: "have", label: _t("I have it"), on: item.can_have, why: "" },
                ];
            }
            if (item.ask_label) {
                const out = [
                    { key: "ask", label: _t("Ask for the number"), on: item.can_ask, why: item.ask_why_not },
                    { key: "have", label: _t("I have the number"), on: item.can_have, why: "" },
                ];
                return item.can_skip ? [...out, skip] : out;
            }
            const came = { key: "have", label: _t("Came across"), on: true, why: "" };
            return item.can_skip ? [came, skip] : [came];
        }
        if (item.can_number) {
            // P3b (answer a): the card and its number — three answers
            const out = [
                { key: "ask", label: _t("Ask for both"), on: item.can_ask, why: item.ask_why_not },
                { key: "number", label: _t("I have the number"), on: true, why: "" },
                { key: "have", label: _t("I have both"), on: item.can_have, why: "" },
            ];
            return item.can_skip ? [...out, skip] : out;
        }
        const ask = { key: "ask", label: _t("Ask %s", this.first), on: item.can_ask, why: item.ask_why_not };
        const have = { key: "have", label: _t("I have it"), on: item.can_have, why: "" };
        const later = { key: "later", label: _t("Later"), on: true, why: "" };
        return item.can_ask ? [ask, have, skip] : (item.can_skip ? [ask, have, later, skip] : [ask, have, later]);
    }
    setChoice(item, opt) {
        if (!opt.on) {
            this.api.toast(opt.why || _t("This is not possible for this item."), { kind: "info" });
            return;
        }
        this.api.setChoice(item.key, opt.key);
        if (opt.key === "have" || opt.key === "number") {
            this.later(() => this.focusRow(item));
        }
    }
    focusRow(item) {
        const el = this.root.el?.querySelector(`[data-row="${item.key}"] .pbnh-doc-x input, [data-row="${item.key}"] .pbnh-doc-x select, [data-row="${item.key}"] .pbnh-drop`);
        el?.focus();
    }
    /** Arrows move between the possible answers; Enter on "I have it" opens its form. */
    onSegKey(ev, item) {
        const opts = this.options(item).filter((o) => o.on);
        const i = opts.findIndex((o) => o.key === this.choice(item));
        if (ev.key === "ArrowRight" || ev.key === "ArrowDown" || ev.key === "ArrowLeft" || ev.key === "ArrowUp") {
            ev.preventDefault();
            const step = ev.key === "ArrowRight" || ev.key === "ArrowDown" ? 1 : -1;
            const next = opts[(i + step + opts.length) % opts.length];
            this.api.setChoice(item.key, next.key);
            this.later(() => this.root.el?.querySelector(`[data-row="${item.key}"] .pbnh-seg button.is-on`)?.focus());
        } else if (ev.key === "Enter" && !(ev.metaKey || ev.ctrlKey)) {
            ev.preventDefault();
            ev.stopPropagation();
            if (!this.isOpen(item) && item.can_have) {
                this.api.setChoice(item.key, "have");
            }
            this.later(() => this.focusRow(item));
        }
    }
    /** After OWL has drawn the change (the opened form is no longer inert). */
    later(fn) {
        setTimeout(fn, 60);
    }
    optClass(item, opt) {
        return (this.choice(item) === opt.key ? "is-on" : "") + (opt.on ? "" : " is-off");
    }
    tabIndex(item, opt) { return this.choice(item) === opt.key ? "0" : "-1"; }
    needChip(item) {
        return item.need === "first_pay" ? { cls: "pbnh-chip--warn", text: _t("Needed before first pay") }
            : item.need === "joining" ? { cls: "pbnh-chip--p", text: _t("Asked at joining") }
            : { cls: "", text: _t("Optional") };
    }
    rowSub(item) {
        const c = this.choice(item);
        if (item.received) {
            const line = item.received.line;
            if (c === "hiring") {
                return _t("%s. It is read, then a second person approves the account.", line);
            }
            if (item.received.note && c === "ask") {
                // P5a: nothing here reads bank papers — filed, and the account asked
                return item.received.note;
            }
            if (c === "ask" && item.ask_label) {
                return _t("%(line)s. %(first)s is asked for the %(what)s only.",
                          { line, first: this.first, what: item.ask_label });
            }
            if (c === "have" && !item.ask_label && item.key !== "bank") {
                return _t("%s. It is filed in their documents.", line);
            }
            if (c === "skip") {
                return _t("%s. Not filed.", line);
            }
        }
        if (c === "ask") {
            return item.ask_note || _t("%s gives it on My Payobook after the hire is approved.", this.first);
        }
        if (c === "later") {
            return item.ask_why_not || _t("Left for later. Add it on the record.");
        }
        if (c === "skip") {
            return _t("Not asked for.");
        }
        if (c === "number" && docGapOf(this.nh, item) !== "fields") {
            return _t("The number is saved. %(first)s is asked for the %(card)s on My Payobook.",
                      { first: this.first, card: item.upload.label });
        }
        const gap = docGapOf(this.nh, item);
        if (gap === "again") {
            return _t("The page was reloaded, so the file is no longer here. Add the file again.");
        }
        if (gap === "file") {
            return _t("Attach the %s to finish this row.", item.upload.label);
        }
        if (gap === "expiry") {
            return _t("Type the date the %s is valid until.", item.upload.label);
        }
        return item.sub;
    }
    rowClass(item) {
        const c = this.choice(item);
        const gap = docGapOf(this.nh, item);
        return `pbnh-row pbnh-doc is-${c}${gap ? " is-gap" : ""}${gap === "again" ? " is-again" : ""}`;
    }
    isOpen(item) {
        const c = this.choice(item);
        // P4: a paper that came across from Hiring has nothing left to fill in
        return (c === "have" || c === "number") && Boolean(item.fields.length || item.upload);
    }
    showUpload(item) { return Boolean(item.upload) && this.choice(item) === "have"; }
    // P5a: the identity card that came across from Hiring — its valid-until date
    get untilValue() { return String(this.d.hiring_valid_until || ""); }
    onUntil(ev) { this.api.set("hiring_valid_until", ev.target.value || ""); }
    untilHelp(item) {
        return this.untilValue
            ? _t("The card is filed with %s's papers, valid until this date.", this.first)
            : _t("Optional. Without a date the card stays in Hiring until someone files it.");
    }

    // ------------------------------------------------------------ presets
    get canAskAll() { return this.items.some((i) => this.choice(i) !== (i.can_ask ? "ask" : "later")); }
    get canHaveAll() { return this.items.some((i) => i.can_have && this.choice(i) !== "have"); }
    /** Everything the person can give is asked; what only HR keeps goes
     *  back to "Later" (nothing is left half-typed). */
    askAll() { this.api.setChoices(Object.fromEntries(this.items.map((i) => [i.key, i.can_ask ? "ask" : "later"]))); }
    haveAll() { this.api.setChoices(Object.fromEntries(this.items.filter((i) => i.can_have).map((i) => [i.key, "have"]))); }
    get askAllLabel() { return _t("Ask %s for everything", this.first); }

    // ------------------------------------------------------------ typed values
    /** P7: a row's boxes — the bank row's follow the account's country. */
    fieldsOf(item) { return docFieldsOf(this.nh, item); }
    bankFormat(item) { return bankFormatOf(this.nh, item); }
    fieldErr(f) { return this.err(`have-${f.name}`) || this.ui.bankErr[f.name] || ""; }
    maxLen(f) {
        // Validate the whole IFSC after removing separators. A native limit
        // can silently drop the last characters of a formatted paste.
        if (f.fmt === "ifsc") {
            return undefined;
        }
        return f.kind === "code" ? f.max : f.kind === "account" ? f.max + 8 : undefined;
    }
    inputMode(f) {
        return (f.kind === "code" && (f.fmt === "digits" || f.fmt === "bsb"))
            || (f.kind === "account" && !f.letters) ? "numeric" : undefined;
    }
    fid(f) { return `pbnh-f-have-${f.name}`; }
    value(f) {
        const v = haveValueOf(this.nh, f.name);
        return v === undefined || v === null || v === false ? "" : String(v);
    }
    placeholder(item, f) {
        if (item.key === "bank" && f.name === "account_holder") {
            return String(this.d.name || "").trim();
        }
        return "";
    }
    /** P7: codes take their shape while typing (IFSC in capitals, a BSB
     *  with its dash, digits only); India: the bank follows the IFSC. */
    onCodeInput(item, f, ev) {
        const input = ev.target;
        const shaped = shapeCode(f.fmt, input.value);
        if (shaped !== input.value) {
            const caret = shapeCode(f.fmt, input.value.slice(0, input.selectionStart)).length;
            input.value = shaped;
            input.setSelectionRange(caret, caret);
        }
        // Bank suggestions and validation can render again before change
        // fires. Keep the controlled input's draft current on every edit.
        this.api.setHave(f.name, shaped);
        delete this.ui.bankErr[f.name];
        if (f.fmt === "ifsc" && shaped.length >= 4) {
            this.bankFromIfsc(item, shaped);
        }
    }
    bankFromIfsc(item, ifsc) {
        const fmt = this.bankFormat(item);
        if (((item.bank || {}).directory || {})[fmt] !== "prefix") {
            return;
        }
        const name = haveValueOf(this.nh, "bank_name");
        if (name && !this.ui.bankAuto.bank_name) {
            return;                                     // typed by hand: never overwritten
        }
        const box = this.fieldsOf(item).find((x) => x.name === "bank_name");
        const hit = ((box && box.options) || []).find((o) => (o.code || "").toUpperCase() === ifsc.slice(0, 4));
        if (hit && hit.value !== name) {
            this.ui.bankAuto.bank_name = hit.value;
            this.api.setHave("bank_name", hit.value);
        }
    }
    /** Singapore, Indonesia: the bank's code from the directory, once picked. */
    codeFromBank(item, bankName) {
        const fmt = this.bankFormat(item);
        if (((item.bank || {}).directory || {})[fmt] !== "bank_code") {
            return;
        }
        const current = haveValueOf(this.nh, "bank_code");
        if (current && current !== this.ui.bankAuto.bank_code) {
            return;                                     // typed by hand: never overwritten
        }
        const box = this.fieldsOf(item).find((x) => x.name === "bank_name");
        const hit = ((box && box.options) || []).find((o) => o.value.toLowerCase() === String(bankName || "").trim().toLowerCase());
        const code = hit && hit.code ? hit.code : "";
        if (code !== (current || "")) {
            this.ui.bankAuto.bank_code = code;
            this.api.setHave("bank_code", code);
        }
    }
    isAutoBank(f) {
        const v = haveValueOf(this.nh, f.name);
        return Boolean(v && this.ui.bankAuto[f.name] === v);
    }
    autoBankLine(f) {
        return f.name === "bank_name" ? _t("From the IFSC code") : _t("From the bank");
    }
    /** The quick check on leaving a box (the server checks again at Send). */
    checkBank(f, value) {
        const v = String(value || "").trim();
        let msg = "";
        if (f.kind === "code" && v && !codeOk(f, v)) {
            msg = f.bad;
        } else if (f.kind === "account" && v) {
            const clean = v.replace(/[\s.\-/]/g, "");
            const okChars = f.letters ? /^[A-Za-z0-9]+$/.test(clean) : /^\d+$/.test(clean);
            if (!okChars) {
                msg = f.bad;
            } else if (clean.length < f.min || clean.length > f.max) {
                msg = _t("%(hint)s This one has %(n)s.", { hint: f.hint, n: clean.length });
            }
        }
        if (msg) {
            this.ui.bankErr[f.name] = msg;
        } else {
            delete this.ui.bankErr[f.name];
        }
    }
    onValue(f, ev, item) {
        const v = ev.target.value;
        if (item && item.key === "bank") {
            if (f.name === "bank_format") {
                // another country's codes mean nothing here: they go, the
                // bank, the number and the name stay
                this.ui.bankErr = {};
                this.ui.bankAuto = {};
                for (const name of ["bank_code", "branch_code", "bank_swift", "bank_branch"]) {
                    if (haveValueOf(this.nh, name)) {
                        this.api.setHave(name, "");
                    }
                }
                this.api.setHave("bank_format", v);
                this.codeFromBank(item, haveValueOf(this.nh, "bank_name"));
                return;
            }
            if (f.kind === "code" || f.kind === "account") {
                const shaped = f.kind === "code" ? shapeCode(f.fmt, v) : v;
                this.checkBank(f, shaped);
                if (f.name === "bank_code" && shaped !== this.ui.bankAuto.bank_code) {
                    delete this.ui.bankAuto.bank_code;
                }
                this.api.setHave(f.name, shaped);
                return;
            }
            if (f.name === "bank_name") {
                if (v !== this.ui.bankAuto.bank_name) {
                    delete this.ui.bankAuto.bank_name;
                }
                this.api.setHave(f.name, v);
                this.codeFromBank(item, v);
                return;
            }
        }
        if (f.name === "private_phone" && !String(this.d.personal || "").includes("@")
                && (this.d.have || {}).private_phone === undefined) {
            // one source of truth: step 1's personal phone
            this.api.set("personal", v);
            return;
        }
        this.api.setHave(f.name, v);
    }
    inputType(f) { return f.kind === "date" ? "date" : f.kind === "phone" ? "tel" : "text"; }
    listId(f) { return `pbnh-banks-${f.name}`; }
    isRequired(item, f) { return f.required && !(item.key === "bank" && f.name === "account_holder"); }
    /** P7: the select's value — the bank row's country defaults to the country of work. */
    selectValue(item, f) {
        return item.key === "bank" && f.name === "bank_format" ? this.bankFormat(item) : this.value(f);
    }

    // ------------------------------------------------------------ files
    file(item) { return (this.nh.files || {})[item.key] || null; }
    meta(item) { return (this.d.file_meta || {})[item.key] || null; }
    fileErr(item) { return this.ui.fileErr[item.key] || this.err(`file-${item.key}`); }
    dropLabel(item) {
        return this.ui.drag === item.key ? _t("Let go to attach it") : _t("Drop the %s here, or choose it", item.upload.label);
    }
    size(bytes) {
        const mb = bytes / (1024 * 1024);
        return mb >= 1 ? _t("%s MB", formatFloat(mb, { digits: [69, 1] })) : _t("%s KB", Math.max(1, Math.round(bytes / 1024)));
    }
    pick(item) {
        this.root.el?.querySelector(`#pbnh-file-${item.key}`)?.click();
    }
    onDragOver(item, ev) {
        ev.preventDefault();
        this.ui.drag = item.key;
    }
    onDragLeave(item) {
        if (this.ui.drag === item.key) {
            this.ui.drag = "";
        }
    }
    onDrop(item, ev) {
        ev.preventDefault();
        this.ui.drag = "";
        const f = ev.dataTransfer?.files?.[0];
        if (f) {
            this.take(item, f);
        }
    }
    onFileInput(item, ev) {
        const f = ev.target.files && ev.target.files[0];
        ev.target.value = "";
        if (f) {
            this.take(item, f);
        }
    }
    /** The side panel's own rules and sentences, before anything is read. */
    take(item, f) {
        delete this.ui.fileErr[item.key];
        if (!FILE_MIMES.includes(f.type)) {
            this.ui.fileErr[item.key] = _t("Only JPG, PNG or PDF documents are accepted.");
            return;
        }
        if (!f.size || f.size > FILE_MAX) {
            this.ui.fileErr[item.key] = _t("Choose a non-empty file up to 10 MB.");
            return;
        }
        const others = Object.entries(this.nh.files || {}).filter(([k]) => k !== item.key)
            .reduce((n, [, x]) => n + (x.size || 0), 0);
        if (others + f.size > FILES_MAX) {
            this.ui.fileErr[item.key] = _t("The selected files must total 50 MB or less.");
            return;
        }
        const reader = new FileReader();
        reader.onload = () => {
            const data = String(reader.result || "").split(",")[1] || "";
            this.api.setFile(item.key, { name: f.name, mime: f.type, size: f.size, data });
            this.later(() => this.root.el?.querySelector(`[data-row="${item.key}"] .pbnh-file-x`)?.focus());
        };
        reader.onerror = () => { this.ui.fileErr[item.key] = _t("The selected file could not be read."); };
        reader.readAsDataURL(f);
    }
    removeLabel(item) { return _t("Remove %s", (this.file(item) || {}).name || ""); }
    removeFile(item) {
        this.api.setFile(item.key, null);
        this.later(() => this.root.el?.querySelector(`[data-row="${item.key}"] .pbnh-drop`)?.focus());
    }
    onDate(item, which, ev) { this.api.setFileDate(item.key, which, ev.target.value); }
    dateValue(item, which) { return (this.meta(item) || {})[which] || ""; }
    expiryLabel(item) { return item.upload.needs_expiry ? _t("Valid until") : _t("Valid until (if it has a date)"); }

    // ------------------------------------------------------------ summary card
    get tally() { return docTallyOf(this.nh); }
    /** What the person is asked for (a number-only card row asks the card). */
    get asked() { return docAskedOf(this.nh); }
    get day() { return fmtDay(this.d.date_start); }
    get companyName() { return (this.nh.data && this.nh.data.company && this.nh.data.company.name) || ""; }
    /** The address the welcome message goes to: the personal email, else the work email. */
    get address() {
        const personal = String(this.d.personal || "").trim();
        return personal.includes("@") ? personal : String(this.d.work_email || "").trim();
    }
    get loginMode() {
        const w = this.nh.welcome;
        return this.d.login_mode || (w && w.login && w.login.chosen) || (this.address ? "email" : "none");
    }
    get mailOn() { return !this.nh.data || this.nh.data.mail_on !== false; }
    /** none | nobody (no email sign-in) | nomail (site sends no email) | send */
    get invite() {
        if (!this.asked.length) {
            return "none";
        }
        if (this.loginMode !== "email" || !this.address) {
            return "nobody";
        }
        return this.mailOn ? "send" : "nomail";
    }
    get inviteTitle() {
        const n = this.asked.length;
        if (!n) {
            return _t("Nothing to send");
        }
        if (this.invite === "nobody") {
            return n === 1 ? _t("1 thing to finish, no welcome link") : _t("%s things to finish, no welcome link", n);
        }
        return n === 1 ? _t("One link, 1 thing to finish") : _t("One link, %s things to finish", n);
    }
    get inviteLine() {
        const kind = this.invite;
        if (kind === "none") {
            return _t("You have everything, so %s is not asked for anything before the first day.", this.first);
        }
        if (kind === "nobody") {
            if (!this.address) {
                return _t("No email address yet, so no welcome link. Add one in step 1, or %s can finish these after signing in with the employee number.", this.first);
            }
            return this.loginMode === "code"
                ? _t("%s signs in with the employee number, so no welcome link is sent. These are waiting on My Payobook after they sign in.", this.first)
                : _t("%s has no sign-in yet (step 6), so no welcome link is sent. These wait on My Payobook until a sign-in is made.", this.first);
        }
        if (kind === "nomail") {
            return _t("This site does not send email. After approval, copy the welcome link from New joiners and send it yourself.");
        }
        return _t("Sent to %(address)s as soon as the hire is approved. Due before %(day)s.", { address: this.address, day: this.day });
    }
    get inviteFix() {
        if (this.invite !== "nobody") {
            return null;
        }
        return !this.address ? { label: _t("Add an email in step 1"), step: "who", field: "personal" }
            : { label: _t("Change the sign-in in step 6"), step: "welcome", field: false };
    }
    goFix() {
        const fix = this.inviteFix;
        if (fix) {
            this.api.go(fix.step, fix.field);
        }
    }
    get passwordLine() { return _t("%s chooses a password the first time.", this.first); }
    get remindOn() { return this.d.remind !== false; }
    toggleRemind() { this.api.set("remind", !this.remindOn); }
    get remindLabel() {
        return _t("Remind %s every 2 days until it is done, and tell me if it is not done 3 days before the first day.", this.first);
    }
    get remindSub() {
        if (!this.remindOn) {
            return _t("No reminders. You can still send the link again from New joiners.");
        }
        return this.invite === "send" ? ""
            : _t("Without a welcome link only the note to you 3 days before the first day applies.");
    }
    // the phone preview
    get phoneHi() { return _t("Welcome, %s", this.first); }
    get phoneDue() { return _t("Please finish these before %s", this.day); }
    get phoneGo() { return _t("Start · about %s minutes", Math.max(2, Math.round(this.asked.length * 1.5))); }
    get phoneNone() { return _t("See you on %s.", this.day); }
    todoStyle(i) { return `animation-delay:${Math.min(i, 12) * 60}ms`; }

    // ------------------------------------------------------------ the editor
    get editable() { return Boolean(this.docs && this.docs.papers_editable); }
    get editLabel() { return _t("Change what is asked in %s", this.country); }
    get editorTitle() { return _t("Papers for %s", this.country); }
    get editorSub() { return _t("What every new person in %s is asked for. Your changes apply to the next people you add.", this.country); }
    async openEditor() {
        this.ui.editorErr = "";
        try {
            const data = await this.api.orm.call(MODEL, "papers_edit_load", [this.d.payroll_country]);
            this.ui.editor = { ...data, rows: data.rows.map((r) => ({ ...r })) };
            this.ui.adding = "";
        } catch (e) {
            this.api.toast(errorText(e), { kind: "error" });
        }
    }
    closeEditor() {
        this.ui.editor = null;
        requestAnimationFrame(() => this.root.el?.querySelector(".pbnh-doc-edit")?.focus());
    }
    setNeed(row, ev) { row.need = ev.target.value; }
    setLabel(row, ev) { row.label = ev.target.value; }
    addRow() {
        const ed = this.ui.editor;
        const id = Number(this.ui.adding);
        const cat = (ed.others || []).find((o) => o.category_id === id);
        if (!cat) {
            return;
        }
        ed.rows.push({ category_id: cat.category_id, name: cat.name, need: "optional", label: cat.name, usual: "none", usual_label: cat.name });
        ed.others = ed.others.filter((o) => o.category_id !== id);
        this.ui.adding = "";
    }
    changed(row) { return row.need !== row.usual; }
    needLabel(value) { return ((this.ui.editor && this.ui.editor.needs) || []).find((n) => n.value === value)?.label || ""; }
    usualLine(row) {
        return row.usual === "none" ? _t("Not on the usual list") : _t("Usually: %s", this.needLabel(row.usual));
    }
    async saveEditor() {
        const ed = this.ui.editor;
        this.ui.editorBusy = true;
        try {
            await this.api.orm.call(MODEL, "papers_edit_save", [this.d.payroll_country,
                ed.rows.map((r) => ({ category_id: r.category_id, need: r.need, label: r.label }))]);
            this.closeEditor();
            this.api.refreshDocs();
            this.api.refreshDecides();
            this.api.toast(_t("Saved. New people in %s are asked for this list.", this.country));
        } catch (e) {
            this.ui.editorErr = errorText(e);
        } finally {
            this.ui.editorBusy = false;
        }
    }
    async resetEditor() {
        this.ui.editorBusy = true;
        try {
            const data = await this.api.orm.call(MODEL, "papers_edit_reset", [this.d.payroll_country]);
            this.ui.editor = { ...data, rows: data.rows.map((r) => ({ ...r })) };
            this.api.refreshDocs();
            this.api.refreshDecides();
            this.api.toast(_t("Back to the usual list for %s.", this.country));
        } catch (e) {
            this.ui.editorErr = errorText(e);
        } finally {
            this.ui.editorBusy = false;
        }
    }
    goRole() { this.api.go("role", "payroll_country"); }
}
