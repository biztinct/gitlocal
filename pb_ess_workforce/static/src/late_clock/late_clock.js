import { Component } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { standardFieldProps } from "@web/views/fields/standard_field_props";

class LateClock extends Component {
    static props = standardFieldProps;
    static template = "pb_ess_workforce.LateClock";
}

registry.category("fields").add("pb_late_clock", { component: LateClock, supportedTypes: ["char"] });
