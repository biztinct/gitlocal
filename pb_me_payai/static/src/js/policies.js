import { Interaction } from "@web/public/interaction";
import { registry } from "@web/core/registry";

/**
 * Policies (portal3 P1). The page works without this script: the search box
 * is a plain form that reloads the page with ?q=. With it, the cards are
 * filtered by title as the person types. The words shown are the template's;
 * this file holds none.
 */
export class PbMePayaiPolicies extends Interaction {
    static selector = ".pbpo";
    dynamicContent = {
        "form[data-pbpo-search]": {
            "t-on-submit.withTarget": this.onSubmit,
        },
        "input[data-pbpo-q]": {
            "t-on-input.withTarget": this.onInput,
        },
    };

    start() {
        const form = this.el.querySelector("form[data-pbpo-search]");
        if (form) {
            form.classList.add("is-live");
        }
        const input = this.el.querySelector("input[data-pbpo-q]");
        if (input && input.value) {
            this.filter(input.value);
        }
    }

    onSubmit(ev) {
        ev.preventDefault();
    }

    onInput(ev, input) {
        this.filter(input.value);
    }

    filter(value) {
        const needle = (value || "").trim().toLowerCase();
        let shown = 0;
        for (const card of this.el.querySelectorAll("[data-pbpo-title]")) {
            const hit = !needle || card.dataset.pbpoTitle.includes(needle);
            card.hidden = !hit;
            if (hit) {
                shown += 1;
            }
        }
        const none = this.el.querySelector("[data-pbpo-none]");
        if (none) {
            none.hidden = shown > 0;
        }
    }
}

registry.category("public.interactions").add("pb_me_payai.policies", PbMePayaiPolicies);
