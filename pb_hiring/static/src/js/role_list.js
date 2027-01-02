/** @odoo-module **/
/**
 * OPENROLE P6 (§5.1) — the plain list of hiring requests (the "Hiring
 * requests" window action, an agency's "Roles … is working on") keeps its
 * rows, its filters and its columns; opening a row goes to the role's own page
 * on the Hiring board, and "New" opens the guided "Open a role" screen — never
 * the old nine-step form. Precedent: `pb_formula_studio`'s config list.
 */
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { listView } from "@web/views/list/list_view";
import { ListController } from "@web/views/list/list_controller";

export class PbHiringRoleListController extends ListController {
    setup() {
        super.setup();
        this.pbAction = useService("action");
    }
    async createRecord() {
        return this.pbAction.doAction("pb_hiring.action_pb_hiring_role_studio");
    }
    async openRecord(record) {
        return this.pbAction.doAction("pb_hiring.action_pb_hiring_hub", {
            additionalContext: { pb_role_id: record.resId },
        });
    }
}

registry.category("views").add("pb_hiring_role_list", {
    ...listView,
    Controller: PbHiringRoleListController,
});
