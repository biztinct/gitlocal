/** @odoo-module **/
/**
 * TIMESHEETS stage 4 — the ONE way the Timesheets screens write an amount of
 * hours: "8.5" (style "decimal") or "8 h 30 min" (style "hm"), the person's
 * own choice on the switch above the grid. Timeline, Hours grid, the day
 * sheet and every total call `hoursText`; no screen formats hours itself.
 * Python twin: `hours_text` in pb_time_hub/models/time_format.py.
 *
 * Fix round 1 (C8): the decimal comma and the thousands mark follow the
 * language the person chose in Payobook (not the browser's), and a tiny
 * minus never reads "-0".
 */
import { _t } from "@web/core/l10n/translation";
import { localization } from "@web/core/l10n/localization";

export const HOURS_STYLES = ["decimal", "hm"];

function decimalText(n) {
    const hundredths = Math.round(Math.abs(n) * 100);
    if (!hundredths) { return "0"; }
    const sign = n < 0 ? "-" : "";
    const whole = Math.floor(hundredths / 100);
    const frac = String(hundredths % 100).padStart(2, "0").replace(/0+$/, "");
    const point = localization.decimalPoint || ".";
    const sep = localization.thousandsSep || "";
    const grouped = String(whole).replace(/\B(?=(\d{3})+(?!\d))/g, sep);
    return `${sign}${grouped}${frac ? point + frac : ""}`;
}

export function hoursText(value, style = "decimal") {
    const n = Number(value) || 0;
    if (style !== "hm") {
        return decimalText(n);
    }
    const total = Math.round(Math.abs(n) * 60);
    if (!total) { return "0"; }
    const sign = n < 0 ? "-" : "";
    const h = Math.floor(total / 60);
    const m = total % 60;
    // the two unit words: hours "h", minutes "min"
    const uh = _t("h");
    const um = _t("min");
    if (h && m) { return `${sign}${h} ${uh} ${m} ${um}`; }
    if (h) { return `${sign}${h} ${uh}`; }
    return `${sign}${m} ${um}`;
}

/** an amount of whole minutes, the person's way ("8 h 30 min" or "8.5") */
export function minutesText(minutes, style = "decimal") {
    return hoursText((Number(minutes) || 0) / 60, style);
}
