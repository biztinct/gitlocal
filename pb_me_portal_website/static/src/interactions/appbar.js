import { Interaction } from "@web/public/interaction";
import { registry } from "@web/core/registry";

const employeePage = /^(?:\/[a-z]{2,3}(?:[_-][A-Za-z0-9@]+)?)?\/my(?:\/|$)/;

export class PbMeAppbar extends Interaction {
    static selector = "#wrapwrap[data-pbme-shell]";
    dynamicContent = {
        ".o_pbme_back": { "t-on-click": this.goBack },
    };

    start() {
        const bar = this.el.querySelector(".o_pbme_appbar");
        if (!bar) return;
        const observer = new ResizeObserver(() => {
            if (bar.offsetHeight) this.el.style.setProperty("--pbme-bar", bar.offsetHeight + "px");
        });
        observer.observe(bar);
        this.registerCleanup(() => {
            observer.disconnect();
            this.el.style.removeProperty("--pbme-bar");
        });
    }

    goBack(ev) {
        if (ev.ctrlKey || ev.metaKey || ev.shiftKey || ev.altKey || !document.referrer || history.length < 2) return;
        const previous = new URL(document.referrer);
        if (previous.origin === location.origin && employeePage.test(previous.pathname)) {
            ev.preventDefault();
            history.back();
        }
    }
}

registry.category("public.interactions").add("pb_me_portal_website.appbar", PbMeAppbar);
