import { Interaction } from "@web/public/interaction";
import { registry } from "@web/core/registry";

// One choice per person: two people can use one phone in the same session.
const STORAGE_KEY = "pbme.showAmounts." + (document.querySelector("#wrapwrap")?.dataset.pbmeUser || "");

export class PbMePayAmounts extends Interaction {
    static selector = "[data-pbme-pay-page]";
    dynamicContent = {
        ".pbme-amount-toggle": { "t-on-click": this.toggle },
    };

    start() {
        this.amounts = [...this.el.querySelectorAll("[data-pbme-amount]")];
        this.button = this.el.querySelector(".pbme-amount-toggle");
        if (!this.button || !this.amounts.length) return;
        this.phone = window.matchMedia("(max-width: 767.98px)");
        this.revealed = false;
        try {
            this.revealed = sessionStorage.getItem(STORAGE_KEY) === "1";
        } catch {
            // The button still works when browser storage is unavailable.
        }
        const refresh = () => this.renderAmounts();
        if (this.phone.addEventListener) this.phone.addEventListener("change", refresh);
        else this.phone.addListener(refresh);
        this.registerCleanup(() => {
            if (this.phone.removeEventListener) this.phone.removeEventListener("change", refresh);
            else this.phone.removeListener(refresh);
            this.setHidden(false);
            this.button.hidden = true;
        });
        refresh();
        document.documentElement.classList.remove("pbme-pay-wait");
    }

    toggle() {
        if (!this.phone?.matches) return;
        this.revealed = !this.revealed;
        try {
            sessionStorage.setItem(STORAGE_KEY, this.revealed ? "1" : "0");
        } catch {
            // Keep the choice on this page.
        }
        this.renderAmounts();
    }

    renderAmounts() {
        const hidden = this.phone.matches && !this.revealed;
        this.setHidden(hidden);
        this.button.hidden = !this.phone.matches;
        this.button.querySelector(".pbme-amount-show").hidden = !hidden;
        this.button.querySelector(".pbme-amount-hide").hidden = hidden;
    }

    setHidden(hidden) {
        this.el.classList.toggle("pbme-amounts-hidden", hidden);
        for (const amount of this.amounts) {
            const real = amount.querySelector(".pbme-amount-real");
            real.hidden = hidden;
            if (hidden) real.setAttribute("aria-hidden", "true");
            else real.removeAttribute("aria-hidden");
            amount.querySelector(".pbme-amount-mask").hidden = !hidden;
        }
    }
}

registry.category("public.interactions").add("pb_me_portal.pay_amounts", PbMePayAmounts);
