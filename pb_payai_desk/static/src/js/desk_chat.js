/** @odoo-module **/
/**
 * PAYAI DESK P3 — one place to type (pb_payroll_ai_insights' chat in the drawer).
 *
 * While the chip is there, what is typed goes to the Desk. A question that is not
 * about the record (`other`) takes the ordinary road, router and all, as if the
 * chip were not there. Without an open case nothing here does anything.
 */
import { useState } from "@odoo/owl";
import { patch } from "@web/core/utils/patch";
import { useService } from "@web/core/utils/hooks";
import { AiInsightChatEmbedded } from "@pb_payroll_ai_insights/components/ai_insight_chat/ai_insight_chat";
import { DeskBar } from "./desk_switch";
import { say } from "./desk_words";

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
            this._pushHelper({ kind: "desk", card: this.desk.newStuck(caseId).id });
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

    _makeApi() {
        return Object.assign(super._makeApi(...arguments), {
            deskAsk: (text) => this.deskAsk(text),
            deskRetry: (turn, card) => (this.state.isLoading || this.desk.state.busy ? undefined : this._deskRun(turn, card)),
        });
    },
});
