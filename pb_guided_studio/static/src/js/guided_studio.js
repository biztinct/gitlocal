/** @odoo-module **/
import { Component, onWillDestroy, useComponent, useExternalListener, useState } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { useService } from "@web/core/utils/hooks";
import { useSetupAction } from "@web/search/action_hook";
import { router } from "@web/core/browser/router";
import { goBack } from "@pb_hub/js/hub_nav";
import { gsIcon } from "./icons";

export function useGuidedStudio(options) {
    const owner = useComponent();
    const action = useService("action");
    const steps = options.steps;
    const initial = steps.find(s => s.key === router.current.step) || steps[0];
    const state = useState({step: initial.key, seen: {}, saved: "saved", moving: false, toast: "", dialog: null});
    const timers = new Map();
    const serial = new Map();
    let destroyed = false;
    let answer;
    let returnFocus;
    const studio = {
        steps, state, status: options.status,
        get current() { return steps.find(s => s.key === state.step); },
        get index() { return steps.indexOf(this.current); },
        get count() { return steps.filter(s => options.status(s.key).state === "done").length; },
        locked: key => Boolean(options.locked?.(key)),
        async go(key) {
            const step = steps.find(s => s.key === key);
            if (!step || key === state.step || this.locked(key) || state.moving) return;
            state.moving = true;
            try {
                if (await options.onLeaveStep?.(state.step) === false) return;
                state.seen[state.step] = true;
                this.select(key);
            } finally { state.moving = false; }
        },
        select(key) {
            state.step = key;
            owner.props.updateActionState?.({step:key});
            window.requestAnimationFrame(() => {
                const root = document.querySelector(".o_action_manager .pbgs");
                root?.scrollTo(0, 0);
                root?.querySelector("main h1")?.focus({preventScroll:true});
            });
        },
        next() { return this.go(steps[this.index + 1]?.key); },
        back() { return this.go(steps[this.index - 1]?.key); },
        skipToEnd() { return this.go(steps.at(-1).key); },
        primary() { return options.primary ? options.primary() : this.next(); },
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
        toast(message) {
            state.toast = message;
            this.later("toast", 7000, () => { state.toast = ""; });
        },
        confirm(title, line, label) {
            answer?.(false);
            returnFocus = document.activeElement;
            state.dialog = {title, line, label};
            requestAnimationFrame(()=>document.querySelector('.pbgs [role="alertdialog"] button')?.focus());
            return new Promise(resolve => { answer = resolve; });
        },
        closeDialog(ok) {
            state.dialog = null;
            answer?.(ok);
            answer = null;
            if (returnFocus?.isConnected) returnFocus.focus();
        },
    };
    useSetupAction({beforeLeave: () => options.beforeLeave?.() ?? true,
        beforeUnload: ev => {
            if (options.dirty?.()) { ev.preventDefault(); ev.returnValue = ""; }
        }});
    useExternalListener(window, "keydown", ev => {
        if (ev.defaultPrevented || ev.repeat || options.inactive?.()) return;
        if (state.dialog) {
            if (ev.key === "Escape") { ev.preventDefault(); studio.closeDialog(false); }
            if (ev.key === "Tab") {
                const buttons=document.querySelectorAll('.pbgs [role="alertdialog"] button:enabled');
                const first=buttons[0],last=buttons[buttons.length-1];
                if (ev.shiftKey && document.activeElement===first) { ev.preventDefault();last?.focus(); }
                if (!ev.shiftKey && document.activeElement===last) { ev.preventDefault();first?.focus(); }
            }
            return;
        }
        if (ev.altKey && ["ArrowDown", "ArrowUp"].includes(ev.key)) {
            ev.preventDefault();
            if (ev.key === "ArrowDown") { if (studio.index < steps.length-1) studio.primary(); } else studio.back();
        } else if ((ev.ctrlKey || ev.metaKey) && ev.key === "Enter") {
            ev.preventDefault(); studio.primary();
        }
    });
    onWillDestroy(() => {
        destroyed = true;
        timers.forEach(clearTimeout);
        answer?.(false);
    });
    return studio;
}

export class GuidedStudio extends Component {
    static template = "pb_guided_studio.Studio";
    static props = ["studio", "crumbs", "backLabel", "chip?", "readonly?", "readonlyAction?", "loading?", "slots?", "nextDisabled?"];
    icon = gsIcon;
    get s() { return this.props.studio; }
    get group() {
        return {required:_t("Required"),optional:_t("Optional, with defaults"),finish:_t("Finish")};
    }
    get progress() { return _t("%(done)s of %(total)s steps done", {done:this.s.count,total:this.s.steps.length}); }
    get eyebrow() { return _t("Step %(n)s of %(m)s · %(group)s", {n:this.s.index+1,m:this.s.steps.length,group:this.group[this.s.current.group]}); }
    get saved() {
        return {saved:_t("Saved"), saving:_t("Saving…"), failed:_t("Not saved — retrying"), unsaved:_t("Not saved yet")}[this.s.state.saved];
    }
}
