/** @odoo-module **/
/**
 * PAYAI DESK P3 — one place to type (pb_payroll_ai_insights' chat in the drawer).
 *
 * While the chip is there, what is typed goes to the Desk. A question that is not
 * about the record (`other`) takes the ordinary road, router and all, as if the
 * chip were not there. Without an open case nothing here does anything.
 *
 * D10: while a case is open every answer passes `judge` (desk_guard.js) at the one
 * place answers enter the chat, `_pushMessage`. What may not be shown is held back
 * and a card with "Raise a ticket" takes its place.
 */
import { useState } from "@odoo/owl";
import { patch } from "@web/core/utils/patch";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { AiInsightChatEmbedded } from "@pb_payroll_ai_insights/components/ai_insight_chat/ai_insight_chat";
import { deskCardHTML } from "./desk_cards";
import { DeskBar } from "./desk_switch";
import { LESSONS, everydayKey, everydayWalk, judge, tellsSetup } from "./desk_guard";
import { WORDS, say } from "./desk_words";

/** The screen behind a door of the ⌘K list. */
const door = (id) => (registry.category("pb_hub_palette").get(id, null) || {}).action || null;

patch(AiInsightChatEmbedded, { components: { ...AiInsightChatEmbedded.components, DeskBar } });

patch(AiInsightChatEmbedded.prototype, {
    setup() {
        super.setup(...arguments);
        this.desk = useService("payai_desk");
        this.deskState = useState(this.desk.state);
    },

    get placeholder() {
        return this.deskState.case ? say("placeholder", this.props.lang) : super.placeholder;
    },

    /** The quiet questions above the box belong to normal PayAI. */
    get suggestRow() {
        return this.deskState.case ? null : super.suggestRow;
    },

    /** A Desk turn with nothing left to say takes no room in the stream. */
    deskEmpty(msg) {
        void [this.deskState.tick, this.deskState.case];
        return msg.kind === "desk" && !deskCardHTML(this.desk.card(msg.card), this.desk.ui(this.props.lang));
    },

    /** The chip, or the button that offers the open form, is above the box. */
    get deskChip() {
        void this.deskState.tick;
        const s = this.deskState;
        return Boolean(s.case || (s.on && !s.looking && this.desk.formRecord()));
    },

    async submitComposer() {
        const text = this.state.inputText.trim();
        // An answer to a PayAI card keeps its own road (OC-R4).
        if (!text || !this.desk.state.case || !this.props.helper || this._bypassRouter()) {
            return super.submitComposer(...arguments);
        }
        if (this.state.isLoading || this.desk.state.busy) {
            return;
        }
        const spoken = this._takeSpoken(text);
        this.state.inputText = "";
        this._resizeBox();
        await this.deskAsk(text, { spoken });
    },

    async deskAsk(text, { spoken = false } = {}) {
        const question = String(text || "").trim();
        if (!question || this.state.isLoading || this.desk.state.busy || !this.desk.state.case) {
            return;
        }
        this._dropKeptAudio();
        this._stopSpeaking();
        this._collapseContext();
        this.state.voiceHint = "";
        this.state.voiceError = "";
        this._pushMessage({ role: "user", content: question, spoken: !!spoken,
                            chart: null, insights: [], timestamp: new Date().toISOString() });
        const card = this.desk.newAsk(question);
        const turn = this._pushHelper({ kind: "desk", card: card.id, spoken: !!spoken });
        this._scrollToBottom(true);
        await this._deskRun(turn, card);
    },

    async _deskRun(turn, card) {
        const caseId = card.caseId;
        const spoken = !!turn.spoken;
        const came = await this.desk.runAsk(card, () => this._scrollToBottom());
        if (came === "other") {
            this.state.messages = this.state.messages.filter((m) => m.id !== turn.id);
            await this._deskHandOver(card.question, spoken);
            if (!this._deskRefusedLast()) {
                this._pushHelper({ kind: "desk", card: this.desk.newStuck(caseId).id });
            }
            return;
        }
        if (came === "error" || came === "stopped") {
            return;
        }
        if (spoken || this.state.ttsOn) {
            const { state, headline } = card.answer;
            this.speak(state === "unsure" ? say("unsure", this.props.lang) : headline, turn.id);
        }
        // A plan shown before this is no longer the last thing on screen (OC-R3).
        await this._marker("note", "deskAsked");
    },

    /** The ordinary road from the point where the person's words are on screen. */
    async _deskHandOver(text, spoken) {
        this.state.isLoading = true;
        this._scrollToBottom(true);
        try {
            let route = null;
            try {
                route = await this._route(text);
            } catch (error) {
                console.warn("PayAI: the router did not answer", error);
            }
            await this._dispatch(text, route, { spoken });
        } finally {
            this.state.isLoading = false;
            this._scrollToBottom();
        }
    },

    // ------------------------------------------------- what PayAI may not say (D10)
    _pushMessage(msg) {
        if (!this._deskHold && !this.desk.state.case) {
            return super._pushMessage(...arguments);
        }
        const verdict = judge(msg, door);
        if (verdict.turn) {
            return super._pushMessage(verdict.turn);
        }
        if (this._deskHold) {
            // The road is not finished: one card for all of it, at its end.
            this._deskHold.why = this._deskHold.why === "setup" ? "setup" : verdict.refuse;
            return null;
        }
        return this._deskRefuse(verdict.refuse);
    },

    async _dispatch(text, r, opts) {
        if (!this.desk.state.case) {
            return super._dispatch(...arguments);
        }
        const caseId = this.desk.state.case.id;
        const hold = (this._deskHold = { why: "" });
        try {
            if (["payai", "miss", "note"].includes(r && r.route) && tellsSetup(text)) {
                hold.why = "setup";         // asked about set-up: nobody is asked at all
            } else {
                await super._dispatch(...arguments);
            }
        } finally {
            this._deskHold = null;
        }
        if (!hold.why) {
            return;
        }
        // PayAI answered in its own words. A lesson somebody has read is better.
        const key = hold.why === "unsure" && r && r.fallback_key;
        if (LESSONS.has(key) && await this._fallbackAnswer(key, opts && opts.spoken)) {
            return;
        }
        // Another record since then: this question is not part of that one's ticket.
        const same = this.desk.state.case && this.desk.state.case.id === caseId;
        this._deskRefuse(same ? hold.why : "stopped", text, Boolean(opts && opts.spoken));
        await this._marker("note", "deskAsked");
    },

    /** The card in place of the answer. Always null: no answer was drawn. */
    _deskRefuse(why, question = "", spoken = false) {
        const plain = this.desk.state.case ? why : "stopped";
        if (["failed", "stopped"].includes(plain)) {
            this._pushHelper({ kind: "note", note: WORDS[plain] });
            return null;
        }
        if (this._deskRefusedLast()) {
            return null;
        }
        const asked = this.state.messages.filter((m) => m.role === "user").pop();
        const card = this.desk.refuse(question || (asked && asked.content) || "", why);
        const turn = this._pushHelper({ kind: "desk", card: card.id });
        this._scrollToBottom(true);         // the person is waiting for this
        if (spoken || this.state.ttsOn) {
            this.speak(say(why, this.props.lang), turn.id);
        }
        return null;
    },

    _deskRefusedLast() {
        const last = this.state.messages[this.state.messages.length - 1];
        const card = last && last.kind === "desk" ? this.desk.card(last.card) : null;
        return Boolean(card && card.type === "refused" && this.desk.live(card));
    },

    /** An answer that was held back has no turn, and is not read aloud either. */
    speak(text, turnId) {
        if (!turnId && (this._deskHold || this.desk.state.case)) {
            return;
        }
        return super.speak(...arguments);
    },

    /** Nor is it named in the kept conversation. */
    async _marker(kind, key) {
        const hidden = kind === "composed" || (["guide", "explain"].includes(kind) && !everydayKey(key))
            || (kind === "practice" && key && !everydayWalk(key));
        if (hidden && this.desk.state.case) {
            return super._marker("note", "deskAsked");
        }
        return super._marker(...arguments);
    },

    _makeApi() {
        return Object.assign(super._makeApi(...arguments), {
            deskAsk: (text) => this.deskAsk(text),
            deskRefuse: () => this._deskRefuse("setup"),
            deskRetry: (turn, card) => (this.state.isLoading || this.desk.state.busy ? undefined : this._deskRun(turn, card)),
        });
    },
});
