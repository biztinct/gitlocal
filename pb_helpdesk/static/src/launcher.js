/** @odoo-module **/
import { Component, onMounted, useExternalListener, useState, xml } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { Dropdown } from "@web/core/dropdown/dropdown";
import { DropdownItem } from "@web/core/dropdown/dropdown_item";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { user } from "@web/core/user";
import { hubPlace } from "@pb_hub/js/hub_place";
import { modelLocation } from "@pb_hub/js/navigation";
import { openDesk } from "./report";

// Use navigation labels, never the record name, form fields or browser history.
function screenPath(action, app) {
    const route = modelLocation(action?.res_model);
    const hub = hubPlace.tag && hubPlace.tag === action?.tag ? hubPlace : null;
    const lens = hub?.lenses.find((item) => item.key === hub.lens)?.label;
    const location = document.querySelector(".pbhub-location__current")?.textContent;
    // A direct link can leave the app menu on the previous workspace.
    // Payobook's sidebar tracks the active action even in that case.
    const workspace = document.querySelector(".pb-nav-item.active")?.title;
    const module = hub?.hubLabel || route?.label || workspace || app || "Payobook";
    const screen = location || lens || route?.parent || action?.name;
    // Only screen tabs. Ignore chart measures, filters and count badges.
    const tab = document.querySelector([
        ".pbtimehub-lens__tab.is-on > span:nth-child(2)",
        ".pbto-tabs [aria-selected=true] > span:nth-child(2)",
        ".pay-tab.is-on > span", ".pbhr-tab[aria-selected=true]",
        ".pbsf-tabs [aria-selected=true]", ".o_notebook_headers .nav-link.active",
    ].join(","));
    const selected = tab?.textContent.replace(/\s*\d[\d,.]*\s*$/, "");
    return [module, screen, selected, hubPlace.detail === "contract" && _t("Contract")];
}

class HelpMenu extends Component {
    static components = { Dropdown, DropdownItem };
    static props = {};
    static template = xml`
      <div t-if="rights.raiseTicket or rights.browse or rights.team or rights.configure" class="pbd-menu">
        <Dropdown position="'bottom-end'">
          <button class="pbd-trigger" data-coach="helpdesk-menu" title="Helpdesk" aria-label="Helpdesk">
            <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M9.4 9a2.7 2.7 0 1 1 4.4 2.1C12.6 12 12 12.4 12 14m0 2.7v.1"/></svg>
            <span>Helpdesk</span>
          </button>
          <t t-set-slot="content">
            <DropdownItem t-if="rights.raiseTicket" onSelected="() => this.open('report')"><t t-out="words.add"/></DropdownItem>
            <DropdownItem t-if="rights.raiseTicket or rights.browse" onSelected="() => this.open('tickets')"><t t-out="words.tickets"/></DropdownItem>
            <DropdownItem t-if="rights.configure" onSelected="() => this.open('access')"><t t-out="words.access"/></DropdownItem>
            <DropdownItem t-if="rights.team" onSelected="() => this.open('team')"><t t-out="words.team"/></DropdownItem>
          </t>
        </Dropdown>
      </div>`;
    setup() {
        this.action = useService("action");
        this.menu = useService("menu");
        this.notification = useService("notification");
        this.rights = useState({});
        this.words = {
            add: _t("Add Ticket"),
            tickets: _t("Tickets"),
            access: _t("Ticket access"),
            team: _t("Support inbox"),
        };
        // Ticket access opens in another tab. Pick up changes on return.
        this.refresh = async () => {
            const id = user.context.allowed_company_ids?.[0];
            const result = await fetch("/my/helpdesk/access" + (id ? "?cid=" + id : "")).catch(() => null);
            if (result?.ok) Object.assign(this.rights, await result.json().catch(() => ({})));
        };
        onMounted(this.refresh);
        useExternalListener(window, "focus", this.refresh);
    }
    open(view) {
        const url = "/my/helpdesk?view=" + view + "&cid=" + this.rights.company;
        if (view === "report") {
            const path = screenPath(this.action.currentController?.action, this.menu.getCurrentApp()?.name);
            openDesk(url, path, () => {
                // A permission change in another tab must not lose unsaved work here.
                this.refresh();
                this.notification.add(_t("Could not open Add Ticket. Check your access or sign in again."), { type: "warning" });
            });
        } else {
            window.open(url, "_blank", "noopener");
        }
    }
}
registry.category("systray").add("pb_helpdesk.help", { Component: HelpMenu }, { sequence: 64 });
