/** @odoo-module **/
/**
 * <WfDrawer/> — right-side slide-in panel; the person-drawer chassis from
 * mockup A. Callers own the content through the default slot.
 *
 * "Every record is a door" (W5) needs a door that is cheap to open — a drawer,
 * not a route change — which is why this exists before anything uses it.
 *
 * TIMESHEETS stage 3 (all opt-in, so every existing drawer is unchanged):
 *   - `wide`       a wide panel (the day sheet: one row per person);
 *   - `trapFocus`  focus moves into the panel on open, Tab stays inside it,
 *                  and focus goes back to what opened it on close;
 *   - `head` slot  extra controls in the header (day arrows, a Back button).
 * And for every drawer: Esc closes only the TOPMOST drawer, so a drawer
 * opened over another one does not close both.
 */
import { Component, useExternalListener, useRef, onMounted, onWillUnmount } from "@odoo/owl";
import { ic } from "@pb_import_kit/js/import_icons";

const FOCUSABLE = 'a[href], button:not([disabled]), input:not([disabled]):not([type="hidden"]), '
    + 'select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

export class WfDrawer extends Component {
    static template = "pb_wf_kit.WfDrawer";
    static props = {
        title: { type: String },
        subtitle: { type: String, optional: true },
        onClose: { type: Function },
        wide: { type: Boolean, optional: true },
        trapFocus: { type: Boolean, optional: true },
        ariaLabel: { type: String, optional: true },
        slots: { type: Object, optional: true },
    };
    static defaultProps = { subtitle: "", wide: false, trapFocus: false };

    setup() {
        this.scrim = useRef("scrim");
        this.panel = useRef("panel");
        // Bound on document: the drawer is not focusable itself, and an officer
        // reaching for ESC has usually just clicked a row in the grid behind it.
        useExternalListener(document, "keydown", this.onKeydown);
        if (this.props.trapFocus) {
            this._opener = document.activeElement;
            onMounted(() => {
                const el = this.panel.el;
                if (el && !el.contains(document.activeElement)) {
                    const x = el.querySelector(".wfdr-x");
                    (x || el).focus({ preventScroll: true });
                }
            });
            onWillUnmount(() => {
                const back = this._opener;
                if (back && back.isConnected && typeof back.focus === "function") {
                    back.focus({ preventScroll: true });
                }
            });
        }
    }

    ic(n, s = 16) { return ic(n, s); }

    /** true when no other drawer was opened on top of this one */
    get isTop() {
        const all = document.querySelectorAll(".wfdr-scrim");
        return !all.length || !this.scrim.el || all[all.length - 1] === this.scrim.el;
    }

    onKeydown(ev) {
        if (ev.key === "Escape") {
            if (!this.isTop) { return; }
            ev.stopPropagation();
            this.props.onClose();
            return;
        }
        if (ev.key === "Tab" && this.props.trapFocus && this.isTop) {
            const el = this.panel.el;
            if (!el) { return; }
            const items = [...el.querySelectorAll(FOCUSABLE)].filter((n) => n.offsetParent !== null);
            if (!items.length) { return; }
            const firstEl = items[0];
            const lastEl = items[items.length - 1];
            const active = document.activeElement;
            if (!el.contains(active)) {
                ev.preventDefault();
                firstEl.focus();
            } else if (ev.shiftKey && active === firstEl) {
                ev.preventDefault();
                lastEl.focus();
            } else if (!ev.shiftKey && active === lastEl) {
                ev.preventDefault();
                firstEl.focus();
            }
        }
    }
}
