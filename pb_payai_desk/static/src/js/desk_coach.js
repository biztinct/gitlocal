/** @odoo-module **/
/**
 * PAYAI DESK P3 — the Desk inside the one drawer (pb_learn CoachHost).
 *
 * A Desk turn is `{kind: "desk", card: <id>}`; the card itself lives in the
 * service, so it goes on changing while the drawer is shut. Cards arrive only
 * through `openHelper({card})` (ledger C10). Every control is `c-desk` (C2).
 * Both streams draw them: PayAI's chat, and the drawer's own for people without
 * it (C3).
 */
import { useState } from "@odoo/owl";
import { patch } from "@web/core/utils/patch";
import { useBus, useService } from "@web/core/utils/hooks";
import { RT, esc } from "@pb_learn/engine/runtime";
import { COACH_ACTIONS, CoachHost } from "@pb_learn/coach/coach";
import { DeskBar } from "./desk_switch";
import { deskCardHTML } from "./desk_cards";
import { say } from "./desk_words";

COACH_ACTIONS.add("c-desk");

patch(CoachHost, { components: { ...CoachHost.components, DeskBar } });

patch(CoachHost.prototype, {
    setup() {
        super.setup(...arguments);
        this.desk = useService("payai_desk");
        this.deskState = useState(this.desk.state);
        this.desk.view = { show: (card) => this.openHelper({ card: "desk", cardOpts: { id: card.id } }) };
        // The line above the box offers the record of the open form: look again
        // when the screen has settled. Only while there is somebody to see it.
        useBus(this.env.bus, "ACTION_MANAGER:UI-UPDATED", () => {
            if (this.deskState.on && this.state.open) {
                this.desk.bump();
            }
        });
    },

    // ------------------------------------------------------------ the stream
    /** C9: the chat redraws when this changes. */
    get chatPlace() {
        const s = this.deskState;
        return s.enabled ? `${super.chatPlace}|desk${s.on ? 1 : 0}${s.busy ? 1 : 0}.${s.tick}` : super.chatPlace;
    },

    turnMarkup(turn) {
        void [this.deskState.tick, this.deskState.busy, this.deskState.case];
        return super.turnMarkup(turn);
    },

    get bodyHTML() {
        void this.deskState.tick;
        return super.bodyHTML;
    },

    _pushCard(kind, opts = {}) {
        if (kind !== "desk") {
            return super._pushCard(...arguments);
        }
        // Every Desk card is a turn of its own: none is "the live one" that glows.
        delete this._gLive.desk;
        const turn = super._pushCard("desk", {});
        if (turn) {
            turn.card = opts.id;
        }
        return turn;
    },

    _turnHTML(turn, opts) {
        if (!turn || turn.kind !== "desk") {
            return super._turnHTML(...arguments);
        }
        const html = deskCardHTML(this.desk.card(turn.card), {
            lang: RT.lang, busy: this.desk.state.busy, live: (card) => this.desk.live(card),
        });
        return `<div class="lrn-turn ai pdesk${html ? "" : "-none"}" data-turn="${esc(turn.id || "")}">${html}</div>`;
    },

    _clearConversation() {
        this.desk.end();
        return super._clearConversation(...arguments);
    },

    // ----------------------------------------------------------- the controls
    onClick(ev) {
        const el = ev.target.closest && ev.target.closest('[data-act="c-desk"]');
        if (!el) {
            return super.onClick(...arguments);
        }
        ev.preventDefault();
        if (this.menu.open) {
            this.menu.close();
        }
        const holder = el.closest("[data-turn]");
        const turn = holder ? this._findTurn(holder.dataset.turn) : null;
        this._deskAct(el.dataset.key, turn, Number(el.dataset.i) || 0);
        if (holder) {
            this._deskFocus(holder.dataset.turn, el);
        }
    },

    _deskAct(key, turn, index) {
        const desk = this.desk;
        if (key === "helpdesk") {
            desk.openTickets();
            return;
        }
        const card = turn ? desk.card(turn.card) : null;
        if (!card) {
            return;
        }
        if (key === "ask" && card.questions[index]) {
            this._deskAsk(card.questions[index]);
        } else if (key === "retry") {
            this._deskRetry(turn, card);
        } else if (key === "look-again") {
            desk.look(card.model, card.resId, card.el);
        } else if (key === "facts") {
            desk.toggleFacts(card);
        } else if (key === "yes" || key === "no") {
            desk.helped(card, key === "yes");
        } else if (key === "later") {
            desk.notNow(card);
        } else if (key === "ticket") {
            desk.openTicket(card);
        }
    },

    /** The card is redrawn as a whole and the pressed control may be gone. The
     *  keyboard goes to the same control, else to the next thing to press in that
     *  answer, else to the typing box. */
    _deskFocus(turnId, pressed) {
        const { key } = pressed.dataset;
        setTimeout(() => {
            const now = document.activeElement;
            if (pressed.isConnected || (now && now !== document.body)) {
                return;
            }
            const where = `.lrn-drawer [data-turn="${turnId}"] [data-act="c-desk"]`;
            const next = document.querySelector(`${where}[data-key="${key}"]:not([disabled])`)
                || (key === "no" && document.querySelector(`${where}[data-key="ticket"]`))
                || document.querySelector(".lrn-drawer [data-coach='helper-composer']");
            if (next) {
                next.focus({ preventScroll: true });
                next.scrollIntoView({ block: "nearest" });
            }
        }, 80);
    },

    /** One question about the open record, in whichever stream is showing. */
    _deskAsk(text) {
        if (this.chat) {
            return this._api && this._api.deskAsk(text);
        }
        return this._deskAskHere(text);
    },

    _deskRetry(turn, card) {
        if (this.chat) {
            return this._api && this._api.deskRetry(turn, card);
        }
        return this._deskRunHere(turn, card);
    },

    // ----------------------------------- the drawer's own stream (no PayAI chat)
    onSubmit(ev) {
        if (!this.deskState.case) {
            return super.onSubmit(...arguments);
        }
        ev.preventDefault();
        this._deskAsk(this.state.question);
    },

    onComposerKey(ev) {
        if (this.deskState.case && ev.key === "Enter" && !ev.shiftKey && !ev.isComposing) {
            ev.preventDefault();
            this._deskAsk(this.state.question);
            return;
        }
        super.onComposerKey(...arguments);
    },

    async _deskAskHere(text) {
        const question = String(text || "").trim();
        if (!question || this.state.busy || this.desk.state.busy || !this.desk.state.case) {
            return;
        }
        this.state.question = "";
        this._collapseLocal();
        this._markScreen();
        this.state.turns.push({ id: this._turnId(), kind: "person", text: question, screen: this.state.screen });
        const card = this.desk.newAsk(question);
        await this._deskRunHere(this._pushTurn({ kind: "desk", card: card.id }), card);
    },

    async _deskRunHere(turn, card) {
        const caseId = card.caseId;
        if ((await this.desk.runAsk(card, () => this._scrollFallback())) !== "other") {
            return;
        }
        // Not about this record: exactly as if it had been typed without the chip.
        const at = this.state.turns.findIndex((t) => t.id === turn.id);
        const before = this.state.turns[at - 1];
        this.state.turns.splice(at, 1);
        if (before && before.kind === "person") {
            this.state.turns.splice(at - 1, 1);
        }
        await this.ask(card.question);
        this._pushTurn({ kind: "desk", card: this.desk.newStuck(caseId).id });
    },

    /** The quiet questions above the box belong to normal PayAI. */
    get rowLocal() {
        return this.deskState.case ? "" : super.rowLocal;
    },

    get askPlaceholder() {
        return this.deskState.case ? say("placeholder", RT.lang) : super.askPlaceholder;
    },
});
