import { Interaction } from "@web/public/interaction";
import { registry } from "@web/core/registry";
import { rpc } from "@web/core/network/rpc";

/**
 * WDGAP QF3 — the "Request time off" form on My Leave.
 *
 * The form works without this file: it is a plain multipart POST and the
 * server checks everything again (the part of the day, the times, the
 * documents, the dates). This file holds no words — every sentence is in the
 * QWeb template or comes back from the server — and adds:
 *
 *  - only the controls the chosen kind of leave uses: "Full day / Morning /
 *    Afternoon" for a kind counted in half days, from/to times for a kind
 *    counted in hours, nothing extra for whole days;
 *  - the document block says "needed" for a kind that asks for one;
 *  - the live panel (TIMEOFF2 P2): what you have, what this request takes,
 *    what is left, which days are not counted and why, and who else in your
 *    team is off then (names and dates only), asked from
 *    `/my/work/leave/preview` (read-only) as the fields change. "Send for
 *    approval" waits while the panel says it cannot be sent (the server
 *    still decides);
 *  - the chosen files are named under the buttons; one over 10 MB or of
 *    another kind is flagged before sending (the server still decides).
 */
const MAX_BYTES = 10 * 1024 * 1024;
const TYPES = ["image/jpeg", "image/png", "image/webp", "application/pdf"];
const DEBOUNCE_MS = 250;

function toggle(el, show) {
    if (el) {
        el.classList.toggle("d-none", !show);
    }
}

export class PbEwLeaveForm extends Interaction {
    static selector = "form[data-pbew-leave-form]";
    dynamicContent = {
        _root: {
            "t-on-change.noUpdate": this.onChange,
            "t-on-input.noUpdate": this.onInput,
            "t-on-submit.noUpdate": this.onSubmit,
        },
    };

    setup() {
        this.timer = null;
        this.seq = 0;
        this.sending = false;
    }

    start() {
        toggle(this.q("[data-pbew-docstatic]"), false);
        // the kind colours are data on the page (no inline style is served)
        for (const dot of this.el.querySelectorAll("[data-pbew-color]")) {
            dot.style.background = dot.dataset.pbewColor || "";
        }
        this.refresh();
    }

    destroy() {
        clearTimeout(this.timer);
    }

    q(sel) {
        return this.el.querySelector(sel);
    }

    value(name) {
        const checked = this.el.querySelector(`input[type=radio][name="${name}"]:checked`);
        if (checked) {
            return checked.value;
        }
        const el = this.el.querySelector(`[name="${name}"]:not([type=radio])`);
        return el ? el.value : "";
    }

    selectedType() {
        const opt = this.q("[data-pbew-type]:checked");
        return {
            unit: (opt && opt.dataset.unit) || "day",
            doc: opt && opt.dataset.doc === "1",
        };
    }

    onChange(ev) {
        if (ev.target.matches("[data-pbew-file]")) {
            this.showFiles();
            return;
        }
        this.followFirstDay(ev.target);
        this.refresh();
    }

    onInput(ev) {
        if (ev.target.matches("input[type=date], input[type=time]")) {
            this.followFirstDay(ev.target);
            this.refresh();
        }
    }

    /** A last day that is empty or before the first day follows it. */
    followFirstDay(target) {
        if (!target.matches('[name="date_from"]') || !target.value) {
            return;
        }
        const to = this.q('[name="date_to"]');
        if (to && (!to.value || to.value < target.value)) {
            to.value = target.value;
        }
    }

    onSubmit(ev) {
        if (this.sending) {
            ev.preventDefault();
            return;
        }
        this.sending = true;
        const button = this.el.querySelector("button[type=submit]");
        if (button) {
            button.setAttribute("aria-busy", "true");
        }
    }

    refresh() {
        const { unit, doc } = this.selectedType();
        const from = this.value("date_from");
        const to = this.value("date_to");
        const oneDay = !from || !to || from === to;
        // the part-of-day controls the chosen kind uses, and only those
        toggle(this.q('[data-pbew-part="half_day"]'), unit === "half_day");
        toggle(this.q('[data-pbew-part="hour"]'), unit === "hour");
        for (const el of this.el.querySelectorAll("[data-pbew-many]")) {
            toggle(el, !oneDay);
        }
        toggle(this.q("[data-pbew-one]"), oneDay);
        const pfrom = this.q("[data-pbew-pfrom]");
        if (pfrom) {
            const morning = pfrom.querySelector("[data-pbew-oneonly]");
            if (morning) {
                morning.hidden = !oneDay;
                morning.disabled = !oneDay;
                if (!oneDay && pfrom.value === "am") {
                    pfrom.value = "full";
                }
            }
        }
        // the kind's own fields only: a hidden control must not be sent
        for (const el of this.el.querySelectorAll('[data-pbew-part="half_day"] select')) {
            el.disabled = unit !== "half_day";
        }
        for (const el of this.el.querySelectorAll('[data-pbew-part="hour"] input')) {
            el.disabled = unit !== "hour";
        }
        // documents: prominent when the kind asks for one
        const docs = this.q("[data-pbew-docs]");
        if (docs) {
            docs.classList.toggle("is-needed", doc);
        }
        toggle(this.q("[data-pbew-docneed]"), doc);
        toggle(this.q("[data-pbew-docopt]"), !doc);
        this.schedulePreview();
    }

    schedulePreview() {
        clearTimeout(this.timer);
        this.hold(false);
        this.timer = setTimeout(() => this.preview(), DEBOUNCE_MS);
    }

    async preview() {
        const box = this.q("[data-pbew-preview]");
        if (!box) {
            return;
        }
        const from = this.value("date_from");
        const to = this.value("date_to");
        const typeId = this.value("type_id");
        if (!from || !to || !typeId) {
            toggle(box, false);
            this.hold(false);
            return;
        }
        const { unit } = this.selectedType();
        const seq = ++this.seq;
        box.classList.add("is-stale");
        let res;
        try {
            res = await this.waitFor(
                rpc("/my/work/leave/preview", {
                    type_id: typeId,
                    date_from: from,
                    date_to: to,
                    period_from: unit === "half_day" ? this.value("period_from") : "",
                    period_to: unit === "half_day" && from !== to ? this.value("period_to") : "",
                    hour_from: unit === "hour" ? this.value("hour_from") : "",
                    hour_to: unit === "hour" ? this.value("hour_to") : "",
                    // TIMEOFF2 P3 (ruling A16): the panel's sentences follow
                    // the PAGE's language (/vi/, /id/), not the account's
                    lang: document.documentElement.lang || "",
                })
            );
        } catch {
            box.classList.remove("is-stale");
            this.hold(false);
            return;            // the preview is a help, never a blocker
        }
        if (seq !== this.seq || !res) {
            return;
        }
        box.classList.remove("is-stale");
        const err = this.q("[data-pbew-err]");
        const live = this.q("[data-pbew-live]");
        if (!res.ok) {
            err.textContent = res.error || "";
            toggle(err, Boolean(res.error));
            toggle(live, false);
            toggle(box, Boolean(res.error));
            this.hold(Boolean(res.error));
            return;
        }
        err.textContent = res.error || "";
        toggle(err, Boolean(res.error));
        toggle(live, true);
        this.fill(res);
        box.classList.toggle("is-over", Boolean(res.over));
        toggle(box, true);
        this.hold(Boolean(res.blocked || res.clash || res.error));
    }

    /** "Send for approval" waits while the panel says it cannot be sent. */
    hold(on) {
        const send = this.q("[data-pbew-send]");
        if (send) {
            send.disabled = Boolean(on);
            send.setAttribute("aria-disabled", on ? "true" : "false");
        }
    }

    num(v) {
        const n = Math.round(Number(v || 0) * 100) / 100;
        // Use the same setting as the balance tiles, including a custom decimal mark.
        const point = this.el?.dataset?.pbewDecimal;
        if (point) return String(n).replace(".", point);
        // A page cached before the setting was added can have a non-BCP 47 code.
        const lang = (document.documentElement.lang || "en").replaceAll("_", "-");
        try {
            return new Intl.NumberFormat(lang, { maximumFractionDigits: 2, useGrouping: false }).format(n);
        } catch (error) {
            if (!(error instanceof RangeError)) throw error;
            return String(n);
        }
    }

    setText(sel, text) {
        for (const el of this.el.querySelectorAll(sel)) {
            el.textContent = text;
        }
    }

    fill(res) {
        const hours = res.unit === "hour";
        for (const el of this.el.querySelectorAll("[data-pbew-unit]")) {
            toggle(el, el.dataset.pbewUnit === (hours ? "hour" : "day"));
        }
        this.setText("[data-pbew-kind]", res.kind_name || "");
        const L = res.ledger;
        const counted = Boolean(res.counted && L);
        toggle(this.q("[data-pbew-counted]"), counted);
        toggle(this.q("[data-pbew-free]"), !counted);
        const values = counted ? {
            given: L.given, taken: L.taken, booked: L.booked, left: L.left, waiting: L.waiting,
            corrected: L.corrected || 0,
            amount: res.amount, left_after: res.left_after,
            left_if_waiting_after: res.left_if_waiting_after,
        } : { amount: res.amount };
        for (const el of this.el.querySelectorAll("[data-pbew-v]")) {
            const v = values[el.dataset.pbewV];
            if (v === undefined) {
                continue;
            }
            const minus = "pbewMinus" in el.dataset;
            el.textContent = minus && Math.abs(v) ? `−${this.num(Math.abs(v))}` : this.num(minus ? 0 : v);
            el.classList.toggle("is-neg", Number(v) < 0 || (el.dataset.pbewV === "amount" && counted));
        }
        if (counted) {
            const base = Math.max(L.given || 0, (L.taken || 0) + (L.booked || 0) + Math.max(0, res.amount || 0), 1);
            const w = (v) => `${Math.max(0, Math.min(100, (Math.max(0, v) / base) * 100))}%`;
            const left = Math.max(0, L.left || 0);
            const bars = {
                taken: w(L.taken), booked: w(L.booked),
                req: w(Math.min(res.amount || 0, left)),
                over: w(Math.max(0, (res.amount || 0) - left)),
            };
            for (const el of this.el.querySelectorAll("[data-pbew-bar]")) {
                el.style.width = bars[el.dataset.pbewBar] || "0%";
                if (el.classList.contains("tk") || el.classList.contains("bk")) {
                    el.style.background = res.kind_color || "";
                }
            }
            for (const el of this.el.querySelectorAll("[data-pbew-key]")) {
                el.style.background = res.kind_color || "";
            }
            for (const el of this.el.querySelectorAll("[data-pbew-ifwait]")) {
                toggle(el, Boolean(L.waiting));
            }
            // TIMEOFF2 P5: a balance correction made by HR, so the steps add up
            for (const el of this.el.querySelectorAll("[data-pbew-ifcorr]")) {
                toggle(el, Number(L.corrected || 0) > 0);
            }
        }
        // short of days: the server's sentence (or the older warning)
        const warn = this.q("[data-pbew-warn]");
        const shortText = res.short_label || res.warning || "";
        warn.textContent = shortText;
        toggle(warn, Boolean(shortText));
        const exp = this.q("[data-pbew-expiry]");
        exp.textContent = shortText ? "" : (res.expiry_note || "");
        toggle(exp, Boolean(!shortText && res.expiry_note));
        // the days counted and the ones skipped, each with its reason
        this.setText("[data-pbew-ctitle]", res.counted_title || "");
        this.setText("[data-pbew-range]", res.range_label || "");
        const skips = this.q("[data-pbew-skipped]");
        skips.replaceChildren(...(res.skipped || []).map((sk) => {
            const li = document.createElement("li");
            const d = document.createElement("span");
            d.textContent = sk.label;
            const why = document.createElement("span");
            why.className = "pbew-skips-w";
            why.textContent = sk.reason_label;
            li.append(d, why);
            return li;
        }));
        toggle(skips, (res.skipped || []).length > 0);
        toggle(this.q("[data-pbew-noskip]"), !(res.skipped || []).length);
        const clash = this.q("[data-pbew-clash]");
        clash.textContent = res.clash ? res.clash.label : "";
        toggle(clash, Boolean(res.clash));
        // teammates away: names and dates only (the server sends nothing more)
        const team = res.team || {};
        toggle(this.q("[data-pbew-team]"), Boolean(team.has_department));
        const list = this.q("[data-pbew-teamlist]");
        list.replaceChildren(...(team.people || []).map((p) => {
            const li = document.createElement("li");
            const n = document.createElement("b");
            n.textContent = p.name;
            const d = document.createElement("span");
            d.textContent = p.dates;
            li.append(n, d);
            return li;
        }));
        toggle(list, (team.people || []).length > 0);
        const more = this.q("[data-pbew-teammore]");
        more.textContent = team.more_label || "";
        toggle(more, Boolean(team.more_label));
        const warnTeam = this.q("[data-pbew-teamwarn]");
        warnTeam.textContent = team.warn_label || "";
        toggle(warnTeam, Boolean(team.warn_label));
        toggle(this.q("[data-pbew-noteam]"), !(team.people || []).length);
        const appr = this.q("[data-pbew-approver]");
        appr.textContent = res.approver_label || "";
        toggle(appr, Boolean(res.approver_label));
    }

    showFiles() {
        const names = [];
        let tooBig = false;
        let wrongKind = false;
        for (const input of this.el.querySelectorAll("[data-pbew-file]")) {
            for (const file of input.files || []) {
                names.push(file.name);
                tooBig = tooBig || file.size > MAX_BYTES;
                wrongKind = wrongKind || (file.type && !TYPES.includes(file.type));
            }
        }
        const label = this.q("[data-pbew-docnames]");
        if (label) {
            label.textContent = names.join(", ");
            toggle(label, names.length > 0);
        }
        toggle(this.q('[data-pbew-docwarn="size"]'), tooBig);
        toggle(this.q('[data-pbew-docwarn="type"]'), wrongKind);
    }
}

/** The "Add a document" form on a row: names the chosen files. */
export class PbEwLeaveDocForm extends Interaction {
    static selector = "form[data-pbew-docform]";
    dynamicContent = {
        _root: { "t-on-change.noUpdate": this.onChange },
    };

    onChange() {
        PbEwLeaveForm.prototype.showFiles.call(this);
    }

    q(sel) {
        return this.el.querySelector(sel);
    }
}

registry.category("public.interactions").add("pb_ess_workforce.leave_form", PbEwLeaveForm);
registry.category("public.interactions").add("pb_ess_workforce.leave_doc_form", PbEwLeaveDocForm);
