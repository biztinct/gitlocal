/** @odoo-module **/
/**
 * PAYAI DESK P3 — one place to type (pb_payroll_ai_insights' chat in the drawer).
 *
 * WHILE THE CHIP IS THERE everything that is asked goes to the Desk, typed or
 * pressed (D10). Ordinary PayAI hears nothing: not the router, not the model, and
 * nothing is saved to its conversation for a question that is not about the record.
 * That one gets a written lesson, or one quiet card (`_deskOther`). The one road
 * left open is a button on an older PayAI card, which answers that card (OC-R4).
 *
 * Without an open case nothing here does anything.
 */
import { useState } from "@odoo/owl";
import { patch } from "@web/core/utils/patch";
import { useService } from "@web/core/utils/hooks";
import { AiInsightChatEmbedded } from "@pb_payroll_ai_insights/components/ai_insight_chat/ai_insight_chat";
import { deskCardHTML } from "./desk_cards";
import { DeskBar } from "./desk_switch";
import { judge } from "./desk_guard";
import { WORDS, say } from "./desk_words";

patch(AiInsightChatEmbedded, { components: { ...AiInsightChatEmbedded.components, DeskBar } });

patch(AiInsightChatEmbedded.prototype, {
    setup() {
        super.setup(...arguments);
        this.desk = useService("payai_desk");
        this.deskState = useState(this.desk.state);
        this.desk.chatBusy = () => !this._discarded && Boolean(this.state?.isLoading);
    },

    get placeholder() {
        return this.deskState.case ? say("placeholder", this.props.lang) : super.placeholder;
    },

    /** A Desk turn with nothing left to say takes no room in the stream. */
    deskEmpty(msg) {
        void [this.deskState.tick, this.deskState.case];
        return msg.kind === "desk" && !deskCardHTML(this.desk.card(msg.card), this.desk.ui(this.props.lang));
    },

    /** The chip, or the buttons for the open form and this screen, are above the box. */
    get deskChip() {
        void this.deskState.tick;
        const s = this.deskState;
        return Boolean(s.case || (s.on && !s.looking));
    },

    async submitComposer() {
        // Still answering: the words stay in the box.
        return this.desk.state.case && this.desk.state.busy ? undefined : super.submitComposer(...arguments);
    },

    /** Typed words, a suggestion, ⌘K: everything that would go to the router. */
    async _routeAndDispatch(text, opts) {
        return this.desk.state.case ? this.deskAsk(text, opts) : super._routeAndDispatch(...arguments);
    },

    /** The only road to PayAI itself. Open only for the answer to a PayAI card, and
     *  for a question that was already on its way when the record was opened. */
    async sendMessage(opts) {
        if (!this.desk.state.case || this._bypassRouter() || (opts && opts._fromComposer)) {
            return super.sendMessage(...arguments);
        }
        const own = opts && typeof opts.text === "string";
        const text = own ? opts.text : this.state.inputText;
        if (!own && !this.state.isLoading && !this.desk.state.busy) {
            this.state.inputText = "";
        }
        return this.deskAsk(text, { spoken: Boolean(opts && opts.spoken) });
    },

    async deskAsk(text, { spoken = false } = {}) {
        const question = String(text || "").trim();
        if (!question || this.state.isLoading || this.state.switchingChat || this.desk.state.busy || !this.desk.state.case) {
            return;
        }
        const version = this._chatVersion;
        const card = this.desk.newAsk(question);
        let waiting = true;
        this.state.isLoading = true;
        try {
            await this._runAnswer((work) => {
                let turn = { spoken };
                if (work.visible()) {
                    this._dropKeptAudio();
                    this._stopSpeaking();
                    this._collapseContext();
                    this.state.voiceHint = "";
                    this.state.voiceError = "";
                    this._pushMessage({ role: "user", content: question, spoken: !!spoken,
                                        chart: null, insights: [], timestamp: new Date().toISOString() });
                    turn = this._pushHelper({ kind: "desk", card: card.id, spoken: !!spoken });
                    this._scrollToBottom(true);
                    this.state.isLoading = false;
                    waiting = false;
                }
                return this._deskRun(turn, card, work);
            });
        } finally {
            if (waiting && this._chatIsCurrent(version)) this.state.isLoading = false;
        }
    },

    async _deskRun(turn, card, work) {
        if (!work) return this._runAnswer((started) => this._deskRun(turn, card, started));
        const spoken = !!turn.spoken;
        const came = await this.desk.runAsk(card, () => {
            if (work.visible()) this._scrollToBottom();
        });
        if (came === "other") {
            await this._deskOther(turn, card, spoken, work);
            return;
        }
        if (came === "error" || came === "stopped") return;
        if (work.visible() && (spoken || this.state.ttsOn)) {
            const { state, headline } = card.answer;
            this.speak(state === "unsure" ? say("unsure", this.props.lang) : headline, turn.id);
        }
        // A plan shown before this is no longer the last thing shown.
        await this._marker("note", "deskAsked", null, work);
    },

    // --------------------------------------------- not about this record (D10)
    /** A written lesson, or the quiet card. Nothing is saved either way. */
    async _deskOther(turn, card, spoken, work) {
        const answer = await this.desk.lesson(card, work.screen);
        if (!work.visible()) return;
        this.state.messages = this.state.messages.filter((m) => m.id !== turn.id);
        if (!this.desk.live(card)) {
            this._pushHelper({ kind: "note", note: WORDS.stopped });
        } else if (answer) {
            this._readHelper(this._pushHelper({ kind: "guide", answer }), spoken);
            this._pushHelper({ kind: "desk", card: this.desk.newStuck(card.caseId).id });
        } else {
            this._deskRefuse(card.question, spoken, card.answer.miss);
        }
    },

    /** The quiet card, for a question or for a pressed button (no question). */
    _deskRefuse(question = "", spoken = false, miss = "onlyThis") {
        if (!this.desk.state.case || (!question && this._deskRefusedLast())) {
            return null;
        }
        const turn = this._pushHelper({ kind: "desk", card: this.desk.refuse(question, miss).id });
        this._scrollToBottom(true);         // the person is waiting for this
        if (spoken || (question && this.state.ttsOn)) {
            this.speak(say(miss, this.props.lang), turn.id);
        }
        return null;
    },

    _deskRefusedLast() {
        const last = this.state.messages[this.state.messages.length - 1];
        const card = last && last.kind === "desk" ? this.desk.card(last.card) : null;
        return Boolean(card && card.type === "refused" && this.desk.live(card));
    },

    /** Ready-made help that a button brings while a record is open passes `judge`. */
    _pushMessage(msg) {
        if (!this.desk.state.case) {
            return super._pushMessage(...arguments);
        }
        const { turn } = judge(msg);
        return turn ? super._pushMessage(Object.assign(turn, { underDesk: true })) : this._deskRefuse();
    },

    /** One line is saved while a record is open: that the Desk was asked. */
    async _marker(kind, key) {
        return this.desk.state.case && key !== "deskAsked" ? undefined : super._marker(...arguments);
    },

    /** A spoken "go ahead" counts only for the last thing shown (OC-R3). What was
     *  shown under the Desk is not saved, so the server cannot know: said here, by
     *  sending the words as typed. The plan card then asks for a tap. */
    _extraSendKwargs() {
        const out = super._extraSendKwargs(...arguments);
        if (out.voice && this._deskShownLast()) {
            delete out.voice;
        }
        return out;
    },

    _deskShownLast() {
        const last = [...this.state.messages].reverse().find((m) => m.kind === "desk" || m.underDesk || m.card);
        return Boolean(last && (last.kind === "desk" || (last.underDesk && !last.card)));
    },

    /** "Close the Desk and ask PayAI": the words go back in the box, not sent. */
    _deskToPayai(question) {
        this.desk.end();
        if (question) {
            this.state.inputText = question;
        }
        setTimeout(() => {
            this._resizeBox();
            if (this.inputRef && this.inputRef.el) {
                this.inputRef.el.focus();
            }
        }, 30);
    },

    _makeApi() {
        return Object.assign(super._makeApi(...arguments), {
            deskAsk: (text) => this.deskAsk(text),
            deskRefuse: () => this._deskRefuse(),
            deskToPayai: (question) => this._deskToPayai(question),
            deskRetry: (turn, card) => (this.state.isLoading || this.desk.state.busy ? undefined : this._deskRun(turn, card)),
        });
    },
});
