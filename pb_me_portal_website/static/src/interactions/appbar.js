import { Interaction } from "@web/public/interaction";
import { registry } from "@web/core/registry";

const employeePage = /^(?:\/[a-z]{2,3}(?:[_-][A-Za-z0-9@]+)?)?\/my(?:\/|$)/;

export class PbMeAppbar extends Interaction {
    static selector = "#wrapwrap[data-pbme-shell]";
    dynamicContent = {
        ".o_pbme_back": { "t-on-click": this.goBack },
    };

    start() {
        const title = this.el.querySelector(".o_pbme_page_title");
        if (title && !title.textContent.trim()) {
            const heading = this.el.querySelector("main h1") || this.el.querySelector("main h2, main h3") ||
                this.el.querySelector("main .breadcrumb-item.active");
            if (heading) title.textContent = heading.textContent.trim();
        }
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
        if (ev.defaultPrevented || ev.button > 0 || ev.ctrlKey || ev.metaKey || ev.shiftKey || ev.altKey ||
            !document.referrer || history.length < 2) return;
        let previous;
        try {
            previous = new URL(document.referrer);
        } catch {
            return;
        }
        if (previous.origin === location.origin && employeePage.test(previous.pathname)) {
            ev.preventDefault();
            history.back();
        }
    }
}

registry.category("public.interactions").add("pb_me_portal_website.appbar", PbMeAppbar);
