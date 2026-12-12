/** @odoo-module **/
import { Component, onWillDestroy, onWillUnmount, useComponent, useEffect, useExternalListener, useRef, useState } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { useService } from "@web/core/utils/hooks";
import { useSetupAction } from "@web/search/action_hook";
import { router } from "@web/core/browser/router";
import { goBack } from "@pb_hub/js/hub_nav";
import { gsIcon } from "./icons";

const TOAST_MS = 7000;
// A toast shows an icon only when the caller names a kind; a plain-string toast looks as it always did.
const TOAST_ICONS = {ok: "checkCircle", error: "triangleAlert", info: "info"};

function reducedMotion() {
    return Boolean(window.matchMedia?.("(prefers-reduced-motion: reduce)").matches);
}

/** The step the studio opens on (D5): `options.initialStep` (a key, or a function returning one) wins;
 *  else `?step=` from the URL, but only when the URL's action is this action; else the first step. */
function firstStep(owner, options) {
    const steps = options.steps;
    const asked = typeof options.initialStep === "function" ? options.initialStep() : options.initialStep;
    const given = asked && steps.find(s => s.key === asked);
    if (given) return given;
    const route = router.current;
    const act = owner.props.action || {};
    const own = [act.id, act.xml_id, act.path].some(key => key && String(key) === String(route.action));
    return (own && steps.find(s => s.key === route.step)) || steps[0];
}

export function useGuidedStudio(options) {
    const owner = useComponent();
    const action = useService("action");
    // OPENROLE P6 (OR20): the web client's hotkey service takes Escape before any window listener sees it, so
    // the in-page question registers its own "escape" through that service while it is open (newest wins).
    const hotkey = useService("hotkey");
    const steps = options.steps;
    const state = useState({step: firstStep(owner, options).key, seen: {}, saved: "saved", moving: false,
        toast: null, dialog: null, turn: 0});
    const timers = new Map();
    const serial = new Map();
    let destroyed = false;
    let answer;
    let removeEscape = null;
    let returnFocus;
    let rootRef = null;
    let focusField = "";
    let toastSeq = 0;
    const studio = {
        steps, state, status: options.status,
        /** The shell's root element once `GuidedStudio` is mounted, else null. */
        get rootEl() { return rootRef?.el || null; },
        _attach(ref) { rootRef = ref; },
        _detach(ref) { if (rootRef === ref) rootRef = null; },
        get current() { return steps.find(s => s.key === state.step); },
        get index() { return steps.indexOf(this.current); },
        get count() { return steps.filter(s => options.status(s.key).state === "done").length; },
        locked: key => Boolean(options.locked?.(key)) || options.canGo?.(key) === false,
        canGo: key => steps.some(s => s.key === key) && !studio.locked(key),
        async go(key, opts = {}) {
            const step = steps.find(s => s.key === key);
            if (!step || studio.locked(key) || state.moving) return;
            if (key === state.step) {
                // Choosing the step already shown does not move; a host that keeps its own
                // bookkeeping (onSelect) still hears about it.
                options.onSelect?.(key, key);
                return;
            }
            state.moving = true;
            try {
                if (await options.onLeaveStep?.(state.step) === false) return;
                state.seen[state.step] = true;
                if (options.markSeenOnEnter) state.seen[key] = true;
                studio.select(key, opts);
            } finally { state.moving = false; }
        },
        /** Scroll and focus happen after OWL has patched (effect below), not from a bare rAF (S123). */
        select(key, opts = {}) {
            const from = state.step;
            state.step = key;
            // A host mirroring the step in its own state does it here, in the same tick (one render).
            options.onSelect?.(key, from);
            owner.props.updateActionState?.({step:key});
            focusField = opts.focus || "";
            state.turn++;
        },
        // SETTINGSFLOW P4: `options.nextKey()` / `options.backKey()` (optional) name the step Next / Back go to
        // (a screen whose rail folds some steps away); without them it is the neighbour in the list, as before.
        next() { return studio.go(options.nextKey ? options.nextKey() : steps[studio.index + 1]?.key); },
        back() { return studio.go(options.backKey ? options.backKey() : steps[studio.index - 1]?.key); },
        skipToEnd() { return studio.go(steps.at(-1).key); },
        primary() { return options.primary ? options.primary() : studio.next(); },
        exit() { return goBack(action, {xmlid:options.backXmlid}); },
        async ask(key, method, args, apply) {
            const id = (serial.get(key) || 0) + 1;
            serial.set(key, id);
            const value = await method(...args);
            if (!destroyed && serial.get(key) === id) apply(value);
        },
        later(key, ms, fn) {
            clearTimeout(timers.get(key));
            timers.set(key, setTimeout(fn, ms));
        },
        /** toast(message) or toast(message, {kind: "ok"|"error"|"info", action: {label, run, icon?}, ms}).
         *  `action.icon` (optional) draws a 14 px icon before the action's label. */
        toast(message, opts = {}) {
            const id = ++toastSeq;
            state.toast = message ? {id, msg: String(message), kind: opts.kind || "", action: opts.action || null} : null;
            studio.later("toast", opts.ms || TOAST_MS, () => { if (state.toast?.id === id) state.toast = null; });
        },
        closeToast() {
            clearTimeout(timers.get("toast"));
            state.toast = null;
        },
        toastAction() {
            const shown = state.toast;
            studio.closeToast();
            shown?.action?.run?.();
        },
        /** confirm(title, line, label) or confirm({title, line, ok, cancel, safe: "ok"|"cancel", scrimCancels, align}).
         *  Without `safe` the old look stays: Cancel (plain, focused) then the ok label (primary).
         *  With `safe` that button is the primary and takes focus; the primary is always on the right.
         *  `align: "end"` keeps both buttons together on the right (default: spread to both sides). */
        confirm(title, line, label) {
            const ask = title && typeof title === "object" ? title : {title, line, ok: label};
            answer?.(false);
            returnFocus = document.activeElement;
            state.dialog = {title: ask.title, line: ask.line || "", ok: ask.ok || "", cancel: ask.cancel || "",
                safe: ["ok", "cancel"].includes(ask.safe) ? ask.safe : "", scrimCancels: Boolean(ask.scrimCancels),
                align: ask.align === "end" ? "end" : ""};
            // Escape gives the safe answer, the same as the "keep" button (Cancel); removed again on close.
            removeEscape?.();
            removeEscape = hotkey.add("escape", () => studio.closeDialog(false), {bypassEditableProtection: true});
            return new Promise(resolve => { answer = resolve; });
        },
        closeDialog(ok) {
            removeEscape?.();
            removeEscape = null;
            state.dialog = null;
            answer?.(ok);
            answer = null;
            if (returnFocus?.isConnected) returnFocus.focus();
        },
    };
    useEffect(turn => {
        if (!turn) return;
        const field = focusField;
        focusField = "";
        requestAnimationFrame(() => {
            const root = studio.rootEl;
            if (!root) return;
            if (options.scroll === "smooth" && !reducedMotion()) root.scrollTo({top: 0, behavior: "smooth"});
            else root.scrollTo(0, 0);
            const target = field && root.querySelector("#" + CSS.escape(field));
            if (target) {
                target.focus();
                target.scrollIntoView?.({block: "center"});
            } else {
                root.querySelector("main h1")?.focus({preventScroll:true});
            }
        });
    }, () => [state.turn]);
    useEffect(dialog => {
        if (!dialog) return;
        requestAnimationFrame(() => {
            const box = studio.rootEl?.querySelector('[role="alertdialog"]');
            (dialog.safe ? box?.querySelector(".pbgs-btn--pri") : box?.querySelector("button"))?.focus();
        });
    }, () => [state.dialog]);
    useSetupAction({beforeLeave: (...args) => options.beforeLeave?.(...args) ?? true,
        beforeUnload: ev => {
            if (options.dirty?.()) { ev.preventDefault(); ev.returnValue = ""; }
        }});
    // D3: keys typed in another screen's dialog are not ours. Nothing focused (body) still counts as ours.
    const ownsKey = ev => {
        if (ev.defaultPrevented || ev.repeat || options.inactive?.()) return false;
        const root = studio.rootEl;
        const target = ev.target;
        return Boolean(root) && (target === document.body || target === document.documentElement || root.contains(target));
    };
    // OPENROLE P7 (OR41): Ctrl/Cmd+Enter is taken on the DOCUMENT, on its way up — after the screen's own
    // controls (one that answers Ctrl+Enter itself still wins: it prevents the default) and before the web
    // client's hotkey service on `window`. On a Mac, Control alone is that service's overlay key; the core
    // web build on the server then cancels the very next key (Enter) while it clears the overlays, so a
    // `window` listener never saw Ctrl+Enter there. Stopping here keeps the key ours, as the button is.
    // A screen that listens in the capture phase (`capture: true`) already took the key on `window`.
    useExternalListener(document, "keydown", ev => {
        if (options.capture || !(ev.ctrlKey || ev.metaKey) || ev.key !== "Enter") return;
        if (!ownsKey(ev) || state.dialog) return;
        ev.preventDefault();
        ev.stopPropagation();
        studio.primary();
    });
    // `capture: true` takes the keys before the screen's own controls see them (a control that answers
    // Enter itself does not swallow Ctrl+Enter), and Esc on the in-page dialog stops there.
    useExternalListener(window, "keydown", ev => {
        if (!ownsKey(ev)) return;
        const root = studio.rootEl;
        if (state.dialog) {
            if (ev.key === "Escape") {
                ev.preventDefault();
                if (options.capture) ev.stopPropagation();
                studio.closeDialog(false);
            }
            if (ev.key === "Tab") {
                const buttons=root.querySelectorAll('[role="alertdialog"] button:enabled');
                const first=buttons[0],last=buttons[buttons.length-1];
                if (ev.shiftKey && document.activeElement===first) { ev.preventDefault();last?.focus(); }
                if (!ev.shiftKey && document.activeElement===last) { ev.preventDefault();first?.focus(); }
            }
            return;
        }
        if (ev.altKey && ["ArrowDown", "ArrowUp"].includes(ev.key)) {
            ev.preventDefault();
            // `arrowsMove: true`: Alt+Down moves to the next step instead of pressing the primary button
            // (a screen whose primary can be something else than "next", e.g. a Confirm).
            if (ev.key === "ArrowDown") {
                if (studio.index < steps.length-1) { if (options.arrowsMove) studio.next(); else studio.primary(); }
            } else studio.back();
        } else if ((ev.ctrlKey || ev.metaKey) && ev.key === "Enter") {
            ev.preventDefault(); studio.primary();
        }
    }, {capture: Boolean(options.capture)});
    onWillDestroy(() => {
        destroyed = true;
        removeEscape?.();
        removeEscape = null;
        timers.forEach(clearTimeout);
        answer?.(false);
    });
    return studio;
}

export class GuidedStudio extends Component {
    static template = "pb_guided_studio.Studio";
    static props = ["studio", "crumbs?", "backLabel?", "chip?", "readonly?", "readonlyAction?", "loading?", "slots?", "nextDisabled?",
        "rootClass?", "header?", "showSaved?", "skip?", "kbdHint?", "backTitles?", "groups?", "railLabel?", "asideLabel?",
        "railCoach?", "asideCoach?", "asideClass?", "state?", "footer?", "toastClose?", "progressClass?",
        // SETTINGSFLOW P2 (index mode, standard §2.6). Every default leaves the other screens as they were.
        "top?", "progress?", "eyebrow?", "filter?", "dotIcons?", "index?",
        // SETTINGSFLOW P4 ("First time" on a Settings page). Absent = unchanged.
        // `meter: {now, max, label}` replaces the "N of M steps done" count; `fold: {group, open, label, toggle}`
        // draws that group's heading and a Show more / Fold away button where the group sits (the host's
        // `filter` decides which of its steps are shown).
        "meter?", "fold?"];
    icon = gsIcon;
    setup() {
        const ref = useRef("root");
        const studio = this.props.studio;
        studio._attach(ref);
        onWillUnmount(() => studio._detach(ref));
    }
    get s() { return this.props.studio; }
    has(name) { return Boolean(this.props.slots?.[name]); }
    get groups() {
        return this.props.groups || {required:_t("Required"),optional:_t("Optional, with defaults"),finish:_t("Finish")};
    }
    groupLabel(key) { return (key && this.groups[key]) || ""; }
    /** The steps the rail draws: all of them, or those `filter(step)` keeps. Headings follow the visible list. */
    get railSteps() {
        const keep = this.props.filter;
        return keep ? this.s.steps.filter(step => keep(step)) : this.s.steps;
    }
    heading(step, index) {
        return Boolean(this.groupLabel(step.group)) && (!index || this.railSteps[index - 1].group !== step.group);
    }
    /** The number in a dot is the step's place in the whole list, even while a filter hides some. */
    dot(step, index) { return step.n ?? (this.props.filter ? this.s.steps.indexOf(step) : index) + 1; }
    get rootClass() {
        return [this.props.rootClass || "", this.props.index ? "pbgs--index" : "", this.props.top === false ? "pbgs--notop" : ""]
            .filter(Boolean).join(" ");
    }
    get railLabel() { return this.props.railLabel || _t("Steps"); }
    get progress() {
        if (this.props.meter) return this.props.meter.label;
        return _t("%(done)s of %(total)s steps done", {done:this.s.count,total:this.s.steps.length});
    }
    /** The top bar's meter: the step count, or the host's `meter`. */
    get meter() {
        const m = this.props.meter;
        return m ? {now: m.now, max: m.max || 1} : {now: this.s.count, max: this.s.steps.length};
    }
    /** SETTINGSFLOW P4: the folded group's heading and button go just before the rail entry at `index` (or at
     *  the end when `index` is the rail's length): the first entry after the group, once per rail. */
    foldBefore(index) {
        const fold = this.props.fold;
        if (!fold) return false;
        const all = this.s.steps;
        const last = all.reduce((at, step, i) => step.group === fold.group ? i : at, -1);
        if (last < 0) return false;
        const rail = this.railSteps;
        const here = index < rail.length ? all.indexOf(rail[index]) : Infinity;
        const before = index > 0 ? all.indexOf(rail[index - 1]) : -1;
        return here > last && before <= last;
    }
    get foldShown() { return Boolean(this.props.fold) && this.railSteps.some(step => step.group === this.props.fold.group); }
    get eyebrow() {
        if (this.props.eyebrow) return this.props.eyebrow;
        const n = this.dot(this.s.current, this.s.index), m = this.s.steps.length;
        const group = this.groupLabel(this.s.current.group);
        return group ? _t("Step %(n)s of %(m)s · %(group)s", {n, m, group}) : _t("Step %(n)s of %(m)s", {n, m});
    }
    get saved() {
        return {saved:_t("Saved"), saving:_t("Saving…"), failed:_t("Not saved — retrying"), unsaved:_t("Not saved yet")}[this.s.state.saved];
    }
    /** Skip to the end: built-in rule = hidden on the last step, disabled while the last step is locked.
     *  `skip.show === false` hides it; a given `skip.disabled` / `skip.title` replaces the built-in rule. */
    get skip() {
        const given = this.props.skip || {};
        return {
            show: given.show !== false && this.s.index !== this.s.steps.length - 1,
            disabled: "disabled" in given ? Boolean(given.disabled) : this.s.locked(this.s.steps.at(-1).key),
            title: given.title || false,
        };
    }
    get primaryShown() { return this.has("primary") || this.s.index < this.s.steps.length - 1; }
    get toastIcon() { return TOAST_ICONS[this.s.state.toast?.kind] || ""; }
    /** `toastClose: {size, title}`: the close icon's size (default 16) and a "Close" tooltip (default none). */
    get toastCloseSize() { return this.props.toastClose?.size || 16; }
    get toastCloseTitle() { return this.props.toastClose?.title ? _t("Close") : false; }
    onScrim() { if (this.s.state.dialog?.scrimCancels) this.s.closeDialog(false); }
}
