/** @odoo-module **/
/**
 * The hub navigation protocol — one door in, one door back.
 *
 * Every hub in the Option-A IA is reached the same way, and every hand-off says
 * where it came from, so a surface can never be a dead end (W5). Three context
 * keys carry the whole thing:
 *
 *   `pb_lens`   which lens to raise on arrival
 *   `pb_focus`  what a pinned selection MEANS on arrival — `"queue"` says it is
 *               a FILTER, not a drawer to pop over the thing the user came to
 *               read (W26, kept verbatim so hosts write one vocabulary)
 *   `pb_back`   `{ label, tag|xmlid, lens, context }` — the return door, rendered
 *               by <HubShell/> as a <HubBackChip/> in the command bar, and by any
 *               plain cockpit that asks `hubBack(this.props)` for one
 *
 * `pb_mission` reads its lens from `pb_shell_lens` instead, because it forwards
 * `pb_lens` unchanged to the Time hub inside it. That is not a second protocol
 * to support forever, it is one existing consumer — so `openHub` takes a
 * `lensKey` and the palette's Mission Control entries set it. Nothing is
 * rewritten in pb_mission for this cycle (binding non-goal).
 */
import { Component } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { ic } from "@pb_import_kit/js/import_icons";

/** The context key a plain pb_hub shell reads its arrival lens from. */
export const HUB_LENS_KEY = "pb_lens";
const RETURN_SESSION = `${Date.now()}-${Math.random()}`;

/**
 * Keyboard movement inside a lens rail (NAV P1, ledger R1).
 *
 * ArrowUp / ArrowDown move focus to the previous / next rail button and wrap
 * around; Home / End jump to the first / last. On the phone strip (< 768px)
 * the rail runs sideways, so ArrowLeft / ArrowRight do the same there. It moves
 * FOCUS only: Enter and Space on a native <button> already click, so opening a
 * lens stays the click handler's job and cannot drift from it.
 *
 * ONE copy for both rails: pb_hub's shell and pb_mission's own rail (which is
 * deliberately not on the kit yet) call this with their button selector.
 *
 * @param {KeyboardEvent} ev   the keydown on the rail <nav>
 * @param {string} selector    the rail button selector, e.g. ".pbhub-rail__b"
 * @returns {boolean} true when the key was handled
 */
export function railKeydown(ev, selector) {
    const keys = ["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", "Home", "End"];
    if (!keys.includes(ev.key) || ev.altKey || ev.ctrlKey || ev.metaKey) { return false; }
    const nav = ev.currentTarget;
    if (!nav) { return false; }
    const buttons = [...nav.querySelectorAll(selector)];
    if (!buttons.length) { return false; }
    const at = buttons.indexOf(document.activeElement);
    if (at < 0) { return false; }       // focus is not on a rail button
    let next = at;
    if (ev.key === "Home") { next = 0; }
    else if (ev.key === "End") { next = buttons.length - 1; }
    else if (ev.key === "ArrowUp" || ev.key === "ArrowLeft") {
        next = (at - 1 + buttons.length) % buttons.length;
    } else {
        next = (at + 1) % buttons.length;
    }
    ev.preventDefault();                // the rail scrolls itself into view
    buttons[next].focus();
    if (buttons[next].scrollIntoView) {
        buttons[next].scrollIntoView({ block: "nearest", inline: "nearest" });
    }
    return true;
}

/**
 * Open a hub (or any client action) with the arrival protocol filled in.
 *
 * @param {object} actionService  the "action" service (the caller's, so the
 *                                notification/breadcrumb behaviour is the
 *                                caller's too)
 * @param {object}  opts
 * @param {string} [opts.tag]      client action tag, e.g. "pb_hub_demo"
 * @param {string} [opts.xmlid]    action xmlid — wins over `tag` when both given
 * @param {string} [opts.lens]     lens key to raise on arrival
 * @param {string} [opts.lensKey]  context key for `lens` (default `pb_lens`)
 * @param {string} [opts.focus]    `"queue"` etc. — see W26
 * @param {object} [opts.back]     `{ label, tag|xmlid, lens, context }`, the
 *                                 return door. Its own `context` is what a
 *                                 non-hub cockpit needs to be re-opened ON the
 *                                 record you left it on (a connector id, say) —
 *                                 without it the chip lands on an empty shell.
 * @param {object} [opts.context]  extra context, merged last
 * @param {boolean} [opts.clearBreadcrumbs=true]
 * @returns {Promise} whatever doAction returns
 */
export function openHub(actionService, opts = {}) {
    const {
        tag, xmlid, lens, lensKey = HUB_LENS_KEY, focus, back,
        context = {}, clearBreadcrumbs = true,
    } = opts;
    const target = xmlid || tag;
    if (!target) {
        // A door with no destination is a bug in the CALLER, and swallowing it
        // would make the click look like a slow screen (W40: never catch{}).
        throw new Error("openHub: one of `tag` or `xmlid` is required");
    }
    const controller = actionService.currentController;
    const source = controller?.action;
    // Only retain a controller when it actually is the declared return target.
    const restoreSource = back && source && (
        (back.tag && back.tag === source.tag) ||
        (back.xmlid && back.xmlid === source.xml_id)
    );
    const additionalContext = { ...context };
    if (lens) { additionalContext[lensKey] = lens; }
    if (focus) { additionalContext.pb_focus = focus; }
    // Plain data only: the context crosses `doAction` and may be serialised.
    if (back && (back.tag || back.xmlid)) {
        additionalContext.pb_back = {
            label: back.label || "",
            controllerId: restoreSource ? controller.jsId : "",
            returnSession: restoreSource ? RETURN_SESSION : "",
            tag: back.tag || "",
            xmlid: back.xmlid || "",
            lens: back.lens || "",
            // carried so a back door into a hub that reads another key (e.g.
            // pb_mission's `pb_shell_lens`) still lands on the right lens
            lensKey: back.lensKey || HUB_LENS_KEY,
            // Plain object or nothing. `_t()` returns a String SUBCLASS, so a
            // lazy translation dropped in here would not survive the JSON round
            // trip a context takes — keep ids and technical keys only.
            context: (back.context && typeof back.context === "object")
                ? { ...back.context } : {},
        };
    }
    return actionService.doAction(target, { additionalContext, clearBreadcrumbs: restoreSource ? false : clearBreadcrumbs });
}

/**
 * The return door a client action was opened with, or `null`.
 *
 * <HubShell/> reads this for itself; every OTHER cockpit — one that owns its own
 * header instead of a hub's command bar — asks for it here and renders the same
 * <HubBackChip/> with `tone="light"`. That is the whole of the one-door law on a
 * non-hub surface: the door that sent you says how to get back, and the surface
 * does not have to know who that was.
 *
 * Without an explicit destination, the chip uses the native action stack.
 * Its template hides the control when there is no predecessor.
 */
export function hubBack(props) {
    const b = (props && props.action && props.action.context
               && props.action.context.pb_back) || null;
    // Standalone client actions may have a native predecessor without an
    // explicit hub descriptor. The chip hides itself on a root/direct entry.
    return (b && (b.tag || b.xmlid)) ? b : { fromStack: true };
}

/**
 * Walk back through a return door.
 *
 * BLUEPRINT B4 — <HubBackChip/> has always known how to do this, and it was the
 * only thing that did: a surface that closes an OVERLAY and wants to leave the
 * way it came in (the payslip designer, closed from inside Formula Studio) had
 * no chip to press. Rather than a second copy of four lines that must never
 * drift, the chip's own click handler is this function, and every other caller
 * uses the same one.
 *
 * @param {object} actionService
 * @param {object} back  exactly what `openHub()` wrote into `pb_back`
 */
export function returnCrumb(crumbs, back) {
    if (!back) { return null; }
    const path = (crumbs || []).filter(Boolean).slice(0, -1);
    if (back.returnSession || back.controllerId) {
        return back.returnSession === RETURN_SESSION
            ? path.find(c => c.jsId === back.controllerId) || null : null;
    }
    // XML action defaults describe a fallback parent. A live predecessor is
    // the actual origin and takes precedence over that generic destination.
    return path.at(-1) || null;
}

export function goBack(actionService, back) {
    const previous = returnCrumb(actionService.currentController?.config?.breadcrumbs, back);
    if (previous) { return actionService.restore(previous.jsId); }
    if (!back || !(back.tag || back.xmlid)) { return null; }
    return openHub(actionService, {
        tag: back.tag, xmlid: back.xmlid, lens: back.lens, lensKey: back.lensKey,
        context: back.context || {},
    });
}

/**
 * SETTINGSFLOW tidy 3. A screen opened on its own (menu, address, Command K) has
 * no earlier crumb, so the chip names the `pb_back.label` its ACTION RECORD
 * carries — and an action's context is stored English ("Settings", "People"),
 * never translated. The two words the action records use are named here, so a
 * Vietnamese reader sees "Quay lại Cài đặt"; any other label is shown as given
 * (labels written by code already come through `_t`).
 */
function backWord(label) {
    const words = { Settings: _t("Settings"), People: _t("People") };
    return (label && words[label]) || label;
}

/**
 * The return door, as a chip.
 *
 * <HubShell/> renders it in the command bar whenever the action it was opened
 * with carries `pb_back`; it is exported separately so a lens that owns its own
 * header can render one too. It navigates itself — a back chip that needs its
 * host to wire a callback is a back chip somebody will forget to wire.
 *
 * TWO TONES, because the chip has two backgrounds to sit on. `dark` (the
 * default) is the hub's #241F52 command bar and its styles live inside the
 * `.pbim.pbhub` block. `light` is a white cockpit header — Integrations,
 * Structures, Statutory, Tenants — and it is a SEPARATE root-scoped block,
 * because a cockpit that is not a hub never matches `.pbhub` and would
 * otherwise render white-on-white: styled by accident is how a control
 * disappears without anyone seeing an error (W14's shape).
 */
export class HubBackChip extends Component {
    static template = "pb_hub.HubBackChip";
    static props = {
        // { label, tag|xmlid, lens, context } — exactly what openHub() wrote
        back: { type: Object },
        // "dark" (a hub command bar) | "light" (a white cockpit header)
        tone: { type: String, optional: true },
    };

    setup() {
        this.actionService = useService("action");
    }

    get lite() { return this.props.tone === "light"; }

    ic(n, s = 12) { return ic(n, s); }

    get previous() { return returnCrumb(this.env.config?.breadcrumbs, this.props.back); }
    get hasDestination() {
        return this.props.back.fromStack ? !!this.previous : !!(this.props.back.tag || this.props.back.xmlid);
    }
    get label() { return this.previous?.name || backWord(this.props.back.label) || _t("previous page"); }

    /** Translated here rather than interpolated in the template. */
    get title() { return _t("Back to %s", this.label); }

    /** A CLICK handler, never a lifecycle hook (W21). */
    goBack() {
        return goBack(this.actionService, this.props.back);
    }
}
