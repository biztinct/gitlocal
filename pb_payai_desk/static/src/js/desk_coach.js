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
import { RT, esc, tx } from "@pb_learn/engine/runtime";
import { COACH_ACTIONS, CoachHost } from "@pb_learn/coach/coach";
import { DeskBar } from "./desk_switch";
import { deskCardHTML } from "./desk_cards";
import { everydayTarget, everydayWalk, judge, tellsSetup } from "./desk_guard";
import { WORDS, say } from "./desk_words";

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
        const html = deskCardHTML(this.desk.card(turn.card), this.desk.ui(RT.lang));
        return `<div class="lrn-turn ai pdesk${html ? "" : "-none"}" data-turn="${esc(turn.id || "")}">${html}</div>`;
    },

    _clearConversation() {
        this.desk.end();
        return super._clearConversation(...arguments);
    },

    // ------------------------------------------------ what PayAI may not say (D10)
    /** Without PayAI's chat the answers enter here. With it, the chat judges. */
    _pushTurn(turn) {
        if (this._api || !(this._deskHold || this.desk.state.case)) {
            return super._pushTurn(...arguments);
        }
        const verdict = judge(turn);
        if (verdict.turn) {
            return super._pushTurn(verdict.turn);
        }
        if (this._deskHold) {
            this._deskHold.why = this._deskHold.why === "setup" ? "setup" : verdict.refuse;
            return null;
        }
        return this._deskRefuse(verdict.refuse);
    },

    async _fallbackDispatch(q, r) {
        if (!this.desk.state.case) {
            return super._fallbackDispatch(...arguments);
        }
        const caseId = this.desk.state.case.id;
        const hold = (this._deskHold = { why: "" });
        try {
            if (!["guide", "explain", "practice", "choose"].includes(r.route) && tellsSetup(q)) {
                hold.why = "setup";
            } else {
                await super._fallbackDispatch(...arguments);
            }
        } finally {
            this._deskHold = null;
        }
        if (hold.why) {
            const same = this.desk.state.case && this.desk.state.case.id === caseId;
            this._deskRefuse(same ? hold.why : "stopped", q);
        }
    },

    /** The card in place of an answer, a walkthrough or a "Show me". */
    _deskRefuse(why = "setup", question = "") {
        if (this._api) {
            this._api.deskRefuse();
            return null;
        }
        const plain = this.desk.state.case ? why : "stopped";
        if (["failed", "stopped"].includes(plain)) {
            this._pushTurn({ kind: "note", note: WORDS[plain] });
        } else if (!this._deskRefusedLast()) {
            const asked = this.state.turns.filter((t) => t.kind === "person").pop();
            const card = this.desk.refuse(question || (asked && asked.text) || "", why);
            this._pushTurn({ kind: "desk", card: card.id });
        }
        return null;
    },

    _deskRefusedLast() {
        const last = this.state.turns[this.state.turns.length - 1];
        const card = last && last.kind === "desk" ? this.desk.card(last.card) : null;
        return Boolean(card && card.type === "refused" && this.desk.live(card));
    },

    async startScenario(key) {
        if (this.desk.state.case && !everydayWalk(key)) {
            this._deskRefuse();
            return;
        }
        return super.startScenario(...arguments);
    },

    showMe(anchor) {
        if (this.desk.state.case && !everydayTarget(anchor)) {
            this._deskRefuse();
            return;
        }
        return super.showMe(...arguments);
    },

    /** "Show again" on a line of an earlier conversation. */
    async _expandMarker(id) {
        await super._expandMarker(...arguments);
        const turn = this._findTurn(id);
        if (!turn || !turn.expanded || !this.desk.state.case) {
            return;
        }
        const verdict = judge({ kind: "guide", answer: turn.expanded });
        turn.expanded = verdict.turn ? verdict.turn.answer : null;
        if (verdict.refuse) {
            this._deskRefuse(verdict.refuse, tx(turn.label || ""));
        }
    },

    // ----------------------------------------------------------- the controls
    /** Closed with the keyboard or the X: back to the button that opened it. */
    _onKey(ev) {
        const open = this.state.open;
        super._onKey(...arguments);
        if (ev.key === "Escape" && open && !this.state.open) {
            this._deskFocusBack();
        }
    },

    _deskFocusBack() {
        const used = this.desk.used;
        this.desk.used = null;
        if (!used || !this.desk.state.on) {
            return;
        }
        setTimeout(() => {
            const now = document.activeElement;
            if (now && now !== document.body && !now.closest(".lrn-drawer")) {
                return;                     // the person is already somewhere else
            }
            const row = `[data-desk-model="${used.model}"][data-desk-id="${Number(used.resId)}"] .pdesk-btn`;
            const back = document.querySelector(row) || document.querySelector(".pdesk-pill");
            if (back) {
                back.focus();
            }
        }, 60);
    },

    onClick(ev) {
        const el = ev.target.closest && ev.target.closest('[data-act="c-desk"]');
        if (!el) {
            const open = this.state.open;
            super.onClick(...arguments);
            if (open && !this.state.open && ev.target.closest && ev.target.closest('[data-act="c-close"]')) {
                this._deskFocusBack();
            }
            return;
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
        if (!this._deskRefusedLast()) {
            this._pushTurn({ kind: "desk", card: this.desk.newStuck(caseId).id });
        }
    },

    /** The quiet questions above the box belong to normal PayAI. */
    get rowLocal() {
        return this.deskState.case ? "" : super.rowLocal;
    },

    get askPlaceholder() {
        return this.deskState.case ? say("placeholder", RT.lang) : super.askPlaceholder;
    },
});
