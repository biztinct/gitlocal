/** @odoo-module **/
import { Component, onMounted, useExternalListener, useState, xml } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { Dropdown } from "@web/core/dropdown/dropdown";
import { DropdownItem } from "@web/core/dropdown/dropdown_item";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { user } from "@web/core/user";
import { openDesk } from "./report";

class HelpMenu extends Component {
    static components = { Dropdown, DropdownItem };
    static props = {};
    static template = xml`
      <div t-if="rights.raiseTicket or rights.browse or rights.team or rights.configure" class="pbd-menu">
        <Dropdown position="'bottom-end'">
          <button class="pbd-trigger" title="Helpdesk" aria-label="Helpdesk">
            <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M9.4 9a2.7 2.7 0 1 1 4.4 2.1C12.6 12 12 12.4 12 14m0 2.7v.1"/></svg>
            <span>Helpdesk</span>
          </button>
          <t t-set-slot="content">
            <DropdownItem t-if="rights.raiseTicket" onSelected="() => this.open('report')">Add Ticket</DropdownItem>
            <DropdownItem t-if="rights.raiseTicket or rights.browse" onSelected="() => this.open('tickets')">Tickets</DropdownItem>
            <DropdownItem t-if="rights.configure" onSelected="() => this.open('access')">Ticket access</DropdownItem>
            <DropdownItem t-if="rights.team" onSelected="() => this.open('team')">Support inbox</DropdownItem>
          </t>
        </Dropdown>
      </div>`;
    setup() {
        this.action = useService("action");
        this.menu = useService("menu");
        this.notification = useService("notification");
        this.rights = useState({});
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
            const app = this.menu.getCurrentApp()?.name ||
                document.querySelector(".pb-nav-item.active")?.title || "Payobook";
            const current = document.querySelector(".pbhub-location__current")?.textContent?.trim();
            openDesk(url, app, current || this.action.currentController?.action?.name || app, () => {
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
