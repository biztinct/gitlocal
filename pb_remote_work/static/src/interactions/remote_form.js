import { Interaction } from "@web/public/interaction";
import { registry } from "@web/core/registry";

/**
 * Remote work on My Payobook (PORTAL3 P3). The page works without this
 * script: the form posts, and "Check my request" draws the page again with
 * the summary and the fields a place abroad needs. The script does the same
 * in place and holds NO words:
 *
 *  - the abroad fields show and hide with the place chosen;
 *  - after a pause in typing, the form is posted with `action=check` (which
 *    writes nothing) and the server's own summary — and, when the country
 *    changed, its time zone question — replace the ones on the page;
 *  - the send button locks once pressed, so a double press sends once;
 *  - the one-off `done` key is dropped from the address bar once shown.
 */

const WAIT_MS = 450;

export class PbRemoteForm extends Interaction {
    static selector = "form[data-pbrw-form]";
    dynamicContent = {
        _root: {
            "t-on-input": this.onChange,
            "t-on-change": this.onChange,
            "t-on-submit": this.onSubmit,
        },
    };

    setup() {
        this.timer = null;
        this.seq = 0;
        this.lastCountry = this.value("country_id");
    }

    start() {
        this.toggleAbroad();
        const url = new URL(window.location.href);
        if (url.searchParams.has("done")) {
            url.searchParams.delete("done");
            window.history.replaceState(window.history.state, "", url.pathname + url.search + url.hash);
        }
    }

    destroy() {
        clearTimeout(this.timer);
    }

    value(name) {
        const field = this.el.elements.namedItem(name);
        if (!field) {
            return "";
        }
        if (field instanceof RadioNodeList) {
            return field.value || "";
        }
        return field.value || "";
    }

    toggleAbroad() {
        const abroad = this.value("place_kind") === "abroad";
        for (const block of this.el.querySelectorAll("[data-pbrw-abroad]")) {
            if (block.dataset.pbrwLive === "tz") {
                if (!abroad) {
                    block.hidden = true;
                }
                continue;
            }
            block.hidden = !abroad;
        }
    }

    onChange(ev) {
        if (ev.target && ev.target.name === "place_kind") {
            this.toggleAbroad();
        }
        clearTimeout(this.timer);
        const changedCountry = this.value("country_id") !== this.lastCountry
            || (ev.target && ev.target.name === "place_kind");
        this.timer = setTimeout(() => this.refresh(changedCountry), WAIT_MS);
    }

    async refresh(withZone) {
        const seq = ++this.seq;
        const data = new FormData(this.el);
        data.set("action", "check");
        let html;
        try {
            // the form has a field named "action", which hides form.action
            const response = await fetch(this.el.getAttribute("action") || location.pathname, { method: "POST", body: data, credentials: "same-origin" });
            if (!response.ok) {
                return;
            }
            html = await response.text();
        } catch {
            return;
        }
        if (seq !== this.seq || !this.el.isConnected) {
            return;
        }
        const doc = new DOMParser().parseFromString(html, "text/html");
        const fresh = doc.querySelector("[data-pbrw-live='summary']");
        const summary = document.querySelector("[data-pbrw-live='summary']");
        if (fresh && summary) {
            summary.replaceWith(fresh);
            fresh.classList.add("is-fresh");
            setTimeout(() => fresh.classList.remove("is-fresh"), 700);
        }
        if (withZone) {
            const freshZone = doc.querySelector("[data-pbrw-live='tz']");
            const zone = this.el.querySelector("[data-pbrw-live='tz']");
            if (freshZone && zone && !zone.contains(document.activeElement)) {
                zone.replaceWith(freshZone);
            }
            this.lastCountry = this.value("country_id");
            this.toggleAbroad();
        }
    }

    onSubmit(ev) {
        const button = ev.submitter;
        if (button && button.value === "send") {
            clearTimeout(this.timer);
            // a hidden copy carries the action once the button is locked
            const action = document.createElement("input");
            action.type = "hidden";
            action.name = "action";
            action.value = "send";
            this.el.appendChild(action);
            button.disabled = true;
        }
    }
}

registry.category("public.interactions").add("pb_remote_work.remote_form", PbRemoteForm);
