/** @odoo-module **/
/** PAYAI DESK P3 — the switch in the top bar, next to Helpdesk (F19), and the two
 *  lines around the chat's one typing box: the chip above it, the count under it. */
import { Component, onWillUnmount, useEffect, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { RT } from "@pb_learn/engine/runtime";
import { pageLang } from "./desk_service";
import { say } from "./desk_words";

const HINT_MS = 12000;

export class DeskSwitch extends Component {
    static template = "pb_payai_desk.Switch";
    static props = {};

    setup() {
        this.desk = useService("payai_desk");
        this.state = useState(this.desk.state);
        let timer = 0;
        useEffect((hint) => {
            clearTimeout(timer);
            timer = hint ? setTimeout(() => this.closeHint(), HINT_MS) : 0;
        }, () => [this.state.hint]);
        onWillUnmount(() => clearTimeout(timer));
    }

    say(key) {
        return say(key, pageLang());
    }

    toggle() {
        this.desk.toggle();
    }

    closeHint() {
        this.desk.state.hint = "";
    }
}

registry.category("systray").add("pb_payai_desk.switch", { Component: DeskSwitch }, { sequence: 65 });

/** `part`: "chip" or "meter". `lang` redraws it when the drawer's language flips. */
export class DeskBar extends Component {
    static template = "pb_payai_desk.Bar";
    static props = { part: String, lang: { type: String, optional: true } };

    setup() {
        this.desk = useService("payai_desk");
        this.state = useState(this.desk.state);
    }

    say(key, vars) {
        return say(key, this.props.lang || RT.lang, vars);
    }

    get meter() {
        const { used, limit } = this.state;
        return limit ? this.say("meter", { used, limit }) : "";
    }

    /** The record of the open form, when there is no case yet. */
    get offer() {
        void this.state.tick;
        return this.state.on && !this.state.case && !this.state.looking && Boolean(this.desk.formRecord());
    }

    ask() {
        this.desk.lookAtForm();
    }

    stop() {
        this.desk.end();
    }
}
