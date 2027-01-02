/** @odoo-module **/
import { browser } from "@web/core/browser/browser";
import { router } from "@web/core/browser/router";
import { registry } from "@web/core/registry";
import { Many2One } from "@web/views/fields/many2one/many2one";
import {
    buildM2OFieldDescription,
    Many2OneField,
} from "@web/views/fields/many2one/many2one_field";
import { STUDIO } from "./policy_home";

class PolicyLink extends Many2One {
    get linkHref() {
        const id = this.props.value?.id;
        return id ? router.stateToUrl({ action: "leave-policy", edition: id }) : "/";
    }

    openRecord(mode) {
        const id = this.props.value?.id;
        if (!id) return;
        if (mode === "tab" || mode === "dialog" || !this.props.readonly) {
            // Keep unfinished grants, year openings and assignments in place.
            browser.open(this.linkHref, "_blank", "noopener");
            return;
        }
        return this.action.doAction(STUDIO, { additionalContext: { pb_lp_edition: id } });
    }
}

class PolicyLinkField extends Many2OneField {
    static components = { Many2One: PolicyLink };

    get m2oProps() {
        return {
            ...super.m2oProps,
            canQuickCreate: false,
            createAction: ({ context }) => {
                const route = { action: "leave-policy" };
                if (context.default_name) route.policy_name = context.default_name;
                browser.open(router.stateToUrl(route), "_blank", "noopener");
            },
        };
    }
}

registry.category("fields").add("pblp_policy_link", buildM2OFieldDescription(PolicyLinkField));
