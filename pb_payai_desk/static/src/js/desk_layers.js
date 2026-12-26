/** @odoo-module **/
/**
 * PAYAI DESK P7 — which is on top: PayAI, or the drawer of a record?
 *
 * A record's drawer lies above PayAI's own (1041, 1400, or inside the overlay
 * container), so an answer about it would open underneath. While the Desk is on,
 * PayAI is open and such a drawer is there, PayAI's host carries
 * `data-desk-over`, and desk.scss lifts it just above that drawer. A dialog that
 * opens on top of both stays on top. In every other moment the mark is gone and
 * nothing about the order of things is changed.
 *
 * The drawers read the same mark: Escape then belongs to PayAI alone.
 */
import { DRAWER } from "./desk_rows";

const HOST = ".lrn-coachhost";
const DIALOG = ".o_dialog:not(.o_inactive_modal) .modal";
const OVERLAYS = ".o-overlay-container";

/** "" | "page" | "high" | "overlay". `drawers`: [{overlay, z}] of the open ones. */
export function levelOf({ on, helper, dialog, drawers }) {
    if (!on || !helper || dialog || !drawers.length) {
        return "";
    }
    if (drawers.some((d) => d.z >= 1055)) {
        return "high";
    }
    return drawers.some((d) => d.overlay) ? "overlay" : "page";
}

/** How high a drawer lies: its own number, or its scrim's when it has none. */
function height(el) {
    for (let at = el, n = 0; at && n < 2; at = at.parentElement, n++) {
        const z = Number(getComputedStyle(at).zIndex);
        if (z) {
            return z;
        }
    }
    return 0;
}

/** Reads the page and writes the mark, only when it changes. */
export function settleLayers({ on, helper }) {
    const host = document.querySelector(HOST);
    if (!host) {
        return;
    }
    const drawers = on && helper ? [...document.querySelectorAll(DRAWER)] : [];
    const level = levelOf({
        on, helper, dialog: Boolean(drawers.length && document.querySelector(DIALOG)),
        drawers: drawers.map((el) => ({ overlay: Boolean(el.closest(OVERLAYS)), z: height(el) })),
    });
    if ((host.dataset.deskOver || "") !== level) {
        if (level) {
            host.dataset.deskOver = level;
        } else {
            delete host.dataset.deskOver;
        }
    }
}
