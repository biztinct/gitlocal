/** @odoo-module **/
/**
 * <WfTimeBox/> + <WfTimePicker/> — the one way a Workforce screen asks for a
 * clock time (TIMESHEETS stage 1).
 *
 * WHY HERE. The owner's rule is that every clock time a person sees reads
 * "07:30 AM" and that a time is PICKED, never typed, so it cannot be mistyped.
 * Stage 1 needs it on the Exceptions rows (pb_attendance_flow); stages 3 and 4
 * need the same box on the day sheet and the Hours grid (pb_time_hub,
 * pb_hr_workforce). All of them already depend on this kit, and the kit
 * depends on nothing but web + the theme — so this is the lowest place every
 * one of them can import it from without a new dependency.
 *
 * VALUE. Minutes of the day (0–1439) or null. An empty box is BLANK: no
 * placeholder time, no suggestion. The host owns the value (controlled
 * component): `onChange(minutes|null)` fires as the person picks.
 *
 * KEYBOARD. The box is a real <button>: Tab reaches it, Enter / Space / Arrow
 * down open the picker. Each grid (hours, minutes) is ONE Tab stop: Tab lands
 * on the picked (or first) button and Arrow keys move inside the grid. Picking
 * an hour moves focus straight to the minutes, so 07:30 is Enter, Arrow,
 * Enter. Esc closes and puts focus back on the box. The popover service keeps
 * the panel inside the window.
 */
import { Component, useRef, useState, onMounted, onPatched } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { usePopover } from "@web/core/popover/popover_hook";
import { ic } from "@pb_import_kit/js/import_icons";

const pad2 = (n) => String(n).padStart(2, "0");

/** 450 → "07:30 AM". The owner's format: two-digit hour, AM/PM, no seconds. */
export function clockLabel(minutes) {
    if (minutes === null || minutes === undefined || minutes === "" || isNaN(minutes)) { return ""; }
    const m = ((Number(minutes) % 1440) + 1440) % 1440;
    const h24 = Math.floor(m / 60);
    const h12 = h24 % 12 || 12;
    return `${pad2(h12)}:${pad2(m % 60)} ${h24 < 12 ? "AM" : "PM"}`;
}

/** A naive local "YYYY-MM-DD HH:MM[:SS]" (or ISO) wall-clock string → "07:30 AM".
 *  TIMESHEETS S3: the one way a stored wall-clock string becomes words. */
export function clockOf(text) {
    const m = /(?:^|[ T])(\d{1,2}):(\d{2})/.exec(String(text || ""));
    return m ? clockLabel(Number(m[1]) * 60 + Number(m[2])) : "";
}

/** The pieces of a day in the reader's language: {weekday, day, month}.
 *  Format-context names (Intl `formatToParts`), the same CLDR names the
 *  server's babel `EEE d MMM` uses — so a date reads the same whether the
 *  browser or the server wrote it ("Mon 14 Dec" / "Th 2 14 thg 12").
 *  TIMESHEETS S3 fix round 1 (N5): luxon's `ccc` / `LLL` are the
 *  stand-alone forms ("Tháng 12"), which do not match the server's. */
function dayParts(d, long) {
    const opts = long
        ? { weekday: "long", day: "numeric", month: "long" }
        : { weekday: "short", day: "numeric", month: "short" };
    let parts = [];
    try {
        parts = d.toLocaleParts(opts);
    } catch {
        parts = [];
    }
    const pick = (t) => (parts.find((p) => p.type === t) || {}).value || "";
    let weekday = pick("weekday") || d.toFormat(long ? "cccc" : "ccc");
    if (!long) {
        // Newer browsers (CLDR 46+) shorten Vietnamese weekdays to "Thứ 2";
        // the server's babel, and every server-written label, says "Th 2".
        // Keep the one style whatever the browser's version.
        weekday = weekday.replace(/^Thứ (\d)$/, "Th $1");
    }
    return {
        weekday,
        day: pick("day") || String(d.day),
        month: pick("month") || d.toFormat(long ? "LLLL" : "LLL"),
    };
}

/** "2026-12-14" → "Mon 14 Dec" in the reader's language; the year is added
 *  only when asked (a period that crosses a year). `long` → "Monday 14
 *  December". THE one day formatter of the browser side (TIMESHEETS S3). */
export function dayLabel(iso, withYear = false, long = false) {
    if (!iso) { return ""; }
    const d = luxon.DateTime.fromISO(String(iso).slice(0, 10));
    if (!d.isValid) { return String(iso); }
    const p = dayParts(d, long);
    const out = `${p.weekday} ${p.day} ${p.month}`;
    return withYear ? `${out} ${d.year}` : out;
}

/** "2026-12-14" → "Dec" ("thg 12") — the month word `dayLabel` uses. */
export function monthLabel(iso) {
    if (!iso) { return ""; }
    const d = luxon.DateTime.fromISO(String(iso).slice(0, 10));
    return d.isValid ? dayParts(d, false).month : "";
}

/** 450 → "07:30" — 24-hour, for the wire only, never shown. */
export function wireTime(minutes) {
    if (minutes === null || minutes === undefined) { return ""; }
    const m = ((Number(minutes) % 1440) + 1440) % 1440;
    return `${pad2(Math.floor(m / 60))}:${pad2(m % 60)}`;
}

const HOURS = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12];
const MINUTES = [0, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55];

export class WfTimePicker extends Component {
    static template = "pb_wf_kit.WfTimePicker";
    static props = {
        value: { optional: true },
        label: { type: String, optional: true },
        onChange: { type: Function },
        close: { type: Function },
        onDone: { type: Function, optional: true },
    };

    setup() {
        const v = this.props.value;
        const has = v !== null && v !== undefined && v !== "";
        this.s = useState({
            h: has ? (Math.floor(v / 60) % 12 || 12) : null,
            m: has ? v % 60 : 0,
            ap: has ? (v < 720 ? "AM" : "PM") : null,
        });
        this.root = useRef("root");
        this.HOURS = HOURS;
        this.MINUTES = MINUTES;
        this.pad2 = pad2;
        onMounted(() => {
            // focus the picked hour, else the first hour: the panel opens
            // ready for the keyboard
            const el = this.root.el && this.root.el.querySelector('.wf-tp__g.h button[tabindex="0"]');
            if (el) { el.focus(); }
        });
        // after an hour is picked, the minutes are enabled on the next render:
        // move focus there so the keyboard never walks the other hours
        this._toMinutes = false;
        onPatched(() => {
            if (!this._toMinutes || !this.root.el) { return; }
            this._toMinutes = false;
            const el = this.root.el.querySelector('.wf-tp__g.m button[tabindex="0"]');
            if (el && !el.disabled) { el.focus(); }
        });
    }

    /** Roving Tab stop: the picked button of a grid, else its first. */
    hourTab(h) { return (this.s.h === null ? h === HOURS[0] : this.s.h === h) ? "0" : "-1"; }
    minuteTab(m) {
        const on = this.s.h !== null && MINUTES.includes(this.s.m) ? this.s.m : MINUTES[0];
        return m === on ? "0" : "-1";
    }

    ic(n, s = 15) { return ic(n, s); }

    get value() {
        const { h, m, ap } = this.s;
        if (h === null || !ap) { return null; }
        return ((h % 12) + (ap === "PM" ? 12 : 0)) * 60 + m;
    }
    get display() {
        const { h, m, ap } = this.s;
        return `${h === null ? "--" : pad2(h)}:${h === null ? "--" : pad2(m)} ${ap || "--"}`;
    }
    get t() {
        return {
            hour: _t("Hour"), minute: _t("Minute"),
            earlier: _t("1 minute earlier"), later: _t("1 minute later"),
            clear: _t("Clear"), done: _t("Done"),
        };
    }

    _emit() { this.props.onChange(this.value); }

    setHour(h) {
        this.s.h = h;
        this._toMinutes = true;
        // a first pick of the hour guesses AM/PM from a working day: 6–11 is
        // morning, 12–5 is afternoon. One press to change it.
        if (!this.s.ap) { this.s.ap = h >= 6 && h <= 11 ? "AM" : "PM"; }
        this._emit();
    }
    setMinute(m) {
        if (this.s.h === null) { return; }
        this.s.m = m;
        this._emit();
    }
    nudge(delta) {
        const v = this.value;
        if (v === null) { return; }
        const n = (v + delta + 1440) % 1440;
        this.s.h = Math.floor(n / 60) % 12 || 12;
        this.s.m = n % 60;
        this.s.ap = n < 720 ? "AM" : "PM";
        this._emit();
    }
    setAp(ap) {
        this.s.ap = ap;
        if (this.s.h === null) { this.s.h = 12; }
        this._emit();
    }
    clear() {
        this.s.h = null;
        this.s.m = 0;
        this.s.ap = null;
        this.props.onChange(null);
        this.props.close();
    }
    done() {
        this.props.close();
        if (this.props.onDone) { this.props.onDone(this.value); }
    }

    /** Arrow keys move inside a grid of six columns; Enter/Space press. */
    onGridKey(ev) {
        const keys = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: 6, ArrowUp: -6 };
        if (!(ev.key in keys)) { return; }
        const grid = ev.currentTarget;
        const buttons = [...grid.querySelectorAll("button")];
        const i = buttons.indexOf(document.activeElement);
        if (i < 0) { return; }
        const next = buttons[i + keys[ev.key]];
        if (next) {
            ev.preventDefault();
            next.focus();
        }
    }
}

export class WfTimeBox extends Component {
    static template = "pb_wf_kit.WfTimeBox";
    static props = {
        value: { optional: true },
        onChange: { type: Function, optional: true },
        // the accessible name, e.g. "Clock in for An Nguyen, Mon 9 Nov"
        label: { type: String },
        // a time that came from the clock: greyed, locked, never opens
        locked: { type: Boolean, optional: true },
        lockedTitle: { type: String, optional: true },
        invalid: { type: Boolean, optional: true },
        disabled: { type: Boolean, optional: true },
    };

    setup() {
        this.box = useRef("box");
        this.popover = usePopover(WfTimePicker, {
            position: "bottom-start",
            popoverClass: "wf-tp-pop",
            arrow: false,
            closeOnEscape: true,
            onClose: () => {
                // Esc, a click away or Done: focus goes back to the box
                const el = this.box.el;
                if (el && document.contains(el)) { el.focus(); }
            },
        });
    }

    ic(n, s = 13) { return ic(n, s); }
    get text() { return clockLabel(this.props.value); }
    get isBlank() { return !this.text; }

    open() {
        if (this.props.locked || this.props.disabled || !this.box.el) { return; }
        if (this.popover.isOpen) { this.popover.close(); return; }
        this.popover.open(this.box.el, {
            value: this.props.value,
            label: this.props.label,
            onChange: (v) => this.props.onChange && this.props.onChange(v),
        });
    }
    onKeydown(ev) {
        if (ev.key === "ArrowDown") {
            ev.preventDefault();
            this.open();
        }
    }
}
