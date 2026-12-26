/** @odoo-module **/
/** PAYAI DESK P3 — the `payai_desk` service: the case (desk_case.js) and the row
 *  buttons (desk_rows.js), joined to this browser, this person and this server. */
import { reactive } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { user } from "@web/core/user";
import { RT, reduced } from "@pb_learn/engine/runtime";
import { DeskCase } from "./desk_case";
import { DeskRows } from "./desk_rows";
import { settleLayers } from "./desk_layers";
import { takePictures } from "./desk_pictures";
import { openTicketForm, openTickets, screenPath, ticketRights } from "./desk_ticket";
import { say } from "./desk_words";

/** The top bar and the rows speak the person's own language. */
export const pageLang = () => (String((user.context || {}).lang || user.lang || "").startsWith("vi") ? "vi" : "en");

/** The drawer's language, as the server names it. A person's own English
 *  (dates!) is kept while the drawer is in English. */
function serverLang() {
    const own = String((user.context || {}).lang || "");
    if (RT.lang === "vi") {
        return "vi_VN";
    }
    return own.startsWith("en") ? own : "en_US";
}

/** This person's choices, in this browser. */
function memory(uid) {
    const name = (key) => `pbPayaiDesk.${uid}.${key}`;
    return {
        get(key) {
            try {
                return window.localStorage.getItem(name(key));
            } catch {
                return null;
            }
        },
        set(key, value) {
            try {
                window.localStorage.setItem(name(key), value);
            } catch {
                // A locked browser only forgets the choice.
            }
        },
    };
}

export const payaiDeskService = {
    dependencies: ["orm", "action"],
    start(env, { orm, action }) {
        const call = (lang) => (method, args) =>
            orm.silent.call("payai.desk", method, args, { context: { lang: lang() } });
        const desk = new DeskCase({
            state: reactive({}),
            call: call(serverLang),
            learn: (method, args) => orm.silent.call("learn.intent", method, args),
            lang: () => RT.lang,
            store: memory(user.userId),
            take: takePictures,
            path: () => screenPath(action.currentController && action.currentController.action),
            words: (key) => say(key, RT.lang),
            rights: ticketRights,
            openForm: openTicketForm,
            wait: (ms) => new Promise((resolve) => setTimeout(resolve, ms)),
            still: reduced,
            links: { make: (blob) => URL.createObjectURL(blob), drop: (url) => URL.revokeObjectURL(url) },
        });
        const state = desk.state;
        const rows = new DeskRows({
            // Drawers opened by another screen live in the overlay container.
            roots: () => [document.querySelector(".o_action_manager"), document.querySelector(".o-overlay-container")],
            settled: () => layers(),
            asks: (model) => desk.asks(model),
            press: (model, id, row) => desk.look(model, id, row),
            spot: (model, ids) => call(() => (pageLang() === "vi" ? "vi_VN" : serverLang()))("rpc_spot", [model, ids]),
            words: (key) => say(key, pageLang()),
            picked: () => (state.case ? `${state.case.model}:${state.case.resId}` : ""),
            looking: () => state.looking,
        });
        /** PayAI above the drawer it is asked about (desk_layers.js). `helper`: is
         *  PayAI open? Its host says so (desk_coach.js). */
        let helper = false;
        const layers = () => settleLayers({ on: state.on, helper });
        desk.helperIs = (open) => {
            helper = open;
            layers();
        };
        // Another screen: what the tip said was about the last one.
        env.bus.addEventListener("ACTION_MANAGER:UI-UPDATED", () => {
            if (state.hint === "hintNone") {
                state.hint = "";
            }
            if (state.screenTicket !== "opening") {
                state.screenTicket = "";
            }
        });
        const follow = () => {
            document.body.classList.toggle("pdesk-on", state.on);
            state.on ? rows.start() : rows.stop();
            layers();
        };

        // The rows follow the switch and the case; the watcher follows the page.
        const watched = reactive(state, () => {
            read();
            follow();
            if (state.on) {
                rows.mark();
            }
        });
        const read = () => void [watched.on, watched.case, watched.looking];
        env.bus.addEventListener("ACTION_MANAGER:UI-UPDATED", follow);

        desk.ready = user.isInternalUser === false ? Promise.resolve() : desk.start().then(() => {
            read();
            follow();
        });
        desk.toggle = () => {
            desk.switchTo(!state.on, () => {
                rows.start();
                return rows.count() ? "row" : desk.formRecord() ? "form" : "";
            });
        };
        desk.openTickets = () => openTickets(desk.company);

        /** The record in the open form, when it is one the Desk can explain. */
        desk.formRecord = () => {
            const now = action.currentController;
            const model = now && ((now.props && now.props.resModel) || (now.action && now.action.res_model));
            const form = now && (!now.view || now.view.type === "form");
            const id = form && now.currentState && Number(now.currentState.resId);
            return state.on && id > 0 && desk.asks(model) ? { model, id } : null;
        };
        desk.lookAtForm = () => {
            const record = desk.formRecord();
            return record && desk.look(record.model, record.id,
                document.querySelector(".o_action_manager .o_form_sheet") || document.querySelector(".o_action_manager .o_form_view"));
        };
        return desk;
    },
};

registry.category("services").add("payai_desk", payaiDeskService);
