/** @odoo-module **/
/** PAYAI DESK P3 — standard lists name their rows for the Desk (F23): `data-id` on
 *  a row is not the record's number. Nothing is added for other models. */
import { useState } from "@odoo/owl";
import { patch } from "@web/core/utils/patch";
import { ListRenderer } from "@web/views/list/list_renderer";

patch(ListRenderer.prototype, {
    setup() {
        super.setup(...arguments);
        // A list may also be drawn where the web client's services are not.
        const desk = this.env.services && this.env.services.payai_desk;
        this.payaiDesk = desk ? useState(desk.state) : null;
    },

    deskModel(record) {
        const desk = this.payaiDesk;
        const model = record && record.resModel;
        // An empty list is drawn with made-up rows: there is nothing to ask there.
        const real = record && record.resId && !this.props.list.model.useSampleModel;
        return desk && desk.enabled && real && desk.subjects.includes(model) ? model : undefined;
    },
});
