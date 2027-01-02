import { markup, onWillUnmount, useEffect, useState } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { patch } from "@web/core/utils/patch";
import { AiInsightChat, AiInsightChatEmbedded } from "@pb_payroll_ai_insights/components/ai_insight_chat/ai_insight_chat";
import { AiInsightChatFull } from "@pb_payroll_ai_insights/components/ai_insight_chat/ai_insight_chat_full";
import { ReportPage } from "./report_page";
import { requestChartExplanation } from "./chart_explain_patch";

// Each patch needs its own super chain. The helper inherits the floating chat.
function restoreReport(message) {
    if (message.intent === "payai_report") {
        if (message.card?.kind === "report" && message.card.report_id) {
            message.reportId = message.card.report_id;
        }
        message.card = null;
    }
}

function reportChat(full) {
    return {
        setup() {
            super.setup(...arguments);
            this.reportOrm = this.env.services.orm.silent;
            this.reportFull = full;
            this.report = useState({ page: null, pending: "", error: "" });
            this.reportLabels = {
                changing: _t("Changing this report"),
                close: _t("Stop changing this report"),
                open: _t("Open"),
                explain: _t("Explain this report"),
            };
            this.reportTurn = 0;
            // Embedded requests keep running with their original chat.
            onWillUnmount(() => {
                this.reportChatUnmounted = true;
                if (!this.constructor.embedded) this.finishReportCheck?.(false);
                this.reportTurn++;
            });
        },

        get reportBlocked() {
            return Boolean(this.deskState?.case);
        },

        async reportCall(method, args, model = "pb.payai.report", work) {
            return this.reportOrm.call(model, method, args, work?.kwargs || this._rpcContext?.() || {});
        },

        /** Saved report turns come back as ordinary messages with their
         *  Open button. The card that carried the report's id is dropped, so
         *  the PayAI plan-card template never sees it. */
        async _loadHistory() {
            await super._loadHistory(...arguments);
            for (const m of this.state.messages || []) restoreReport(m);
        },

        reportMessage(role, content, extra = {}, scroll = true) {
            if (this.reportBlocked) {
                return;
            }
            const msg = { role, content, chart: null, insights: [],
                timestamp: new Date().toISOString(), ...extra };
            if (full) {
                this.state.messages.push(msg);
            } else {
                this._pushMessage(msg, scroll);
            }
            if (scroll) {
                this._scrollToBottom(true);
            }
            return this.state.messages.at(-1);
        },

        reportRefusal(messages, showOnReport = true) {
            const text = messages?.join("\n") || _t("I could not do that. Please try again.");
            if (showOnReport && this.report.page) {
                this.report.error = text;
            } else {
                this.report.error = "";
                this.reportMessage("assistant", text);
            }
        },

        closeReport() {
            this.finishReportCheck?.(false);
            if (this.report.pending || this.chartTurnPending) {
                this.reportTurn++;
                this.state.isLoading = false;
                this.chartTurnPending = false;
            }
            Object.assign(this.report, { page: null, pending: "", error: "" });
            this.inputRef.el?.focus();
        },

        async clearHistory() {
            this.finishReportCheck?.(null);
            this.closeReport();
            return super.clearHistory(...arguments);
        },

        // A routed helper turn already passed the gate. An answer to a
        // specific action card must always go straight back to that card.
        async sendMessage(opts) {
            if (opts?._fromComposer || this._bypassRouter?.()) {
                return super.sendMessage(...arguments);
            }
            const own = !full && typeof opts?.text === "string";
            const text = (own ? opts.text : this.state.inputText).trim();
            if (!text || this.state.isLoading || this.state.switchingChat) {
                return;
            }
            if (!own) {
                this.state.inputText = "";
            }
            return this.routeReport(text, opts?.spoken, (work) => {
                if (!full) {
                    return super.sendMessage({ ...opts, text, pushPerson: false, work });
                }
                // The full chat only reads the box. Keep anything newly
                // typed during the check for the person's next question.
                const draft = this.state.inputText;
                this.state.inputText = text;
                const sent = super.sendMessage();
                this.state.inputText = draft;
                return sent;
            });
        },

        async routeReport(text, spoken, ordinary, drawsTurn = full) {
            if (this.state.switchingChat || this.state.isLoading) return;
            if (this.report.page) return this.askReport(text, spoken);
            if (!this.constructor.embedded) return this.checkReportRoute(text, spoken, ordinary, drawsTurn);
            const version = this._chatVersion;
            this.state.isLoading = true;
            try {
                await this._runAnswer((work) => this.checkReportRoute(text, spoken, ordinary, drawsTurn, work));
            } finally {
                if (this._chatIsCurrent(version)) this.state.isLoading = false;
            }
        },

        async checkReportRoute(text, spoken, ordinary, drawsTurn, work) {
            const version = this._chatVersion;
            const visible = () => work ? work.visible() : this._chatIsCurrent(version) && !this.reportChatUnmounted;
            const blocked = () => (!work || visible()) && this.reportBlocked;
            let bubble;
            if (visible()) {
                this._collapseContext?.();
                this.state.showSuggestions = false;
                bubble = this.reportMessage("user", text, { spoken: !!spoken });
                this.state.isLoading = true;
            }
            // Closing the report view or a failed check chooses ordinary chat.
            const closed = new Promise((resolve) => { this.finishReportCheck = resolve; });
            const finishCheck = this.finishReportCheck;
            const chart = !blocked() && this.state.messages.findLast(
                (message) => message.chart && Number.isInteger(message.id) && message.id > 0
            );
            const check = async () => {
                if (chart) {
                    const wantsInsight = await this.reportCall("rpc_wants_insight", [text], undefined, work).catch(() => false);
                    if (this.finishReportCheck !== finishCheck || blocked()) {
                        return false;
                    }
                    if (wantsInsight && this.state.messages.includes(chart)) {
                        return chart;
                    }
                }
                return this.reportCall("rpc_is_report", [text], undefined, work).catch(() => false);
            };
            const requested = await Promise.race([closed, check()]);
            if (this.finishReportCheck === finishCheck) this.finishReportCheck = null;
            if (visible()) this.state.isLoading = false;
            else if (!work) return;
            if (requested === null) {
                return;
            }
            if (chart && requested === chart && !blocked()) {
                return this.explainChartTurn(chart, text, work);
            }
            if (requested && !blocked()) {
                return this.askReport(text, spoken, bubble, work);
            }
            // The full chat and helper router draw their own user turn
            // synchronously. Replace the preview in that same render.
            if (visible() && (drawsTurn || this.reportBlocked)) {
                const index = this.state.messages.indexOf(bubble);
                if (index !== -1) {
                    this.state.messages.splice(index, 1);
                }
            }
            if (visible() && this.reportBlocked) {
                return this.deskAsk(text, { spoken });
            }
            return ordinary(work);
        },

        async explainChartTurn(chart, text, work) {
            if (work && !work.visible()) {
                return requestChartExplanation(this.env, chart, text, work.kwargs);
            }
            const turn = ++this.reportTurn;
            const version = this._chatVersion;
            const messages = this.state.messages;
            this.chartTurnPending = true;
            this.state.isLoading = true;
            this._stopSpeaking?.();
            this._dropKeptAudio?.();
            if (!full) {
                this.state.voiceHint = this.state.voiceError = "";
            }
            const note = await requestChartExplanation(this.env, chart, text, work?.kwargs || this._rpcContext?.() || {});
            const mounted = !this.reportChatUnmounted;
            if (!mounted || !this._chatIsCurrent(version) || !this.chartTurnPending || turn !== this.reportTurn) {
                return;
            }
            this.chartTurnPending = false;
            this.state.isLoading = false;
            if (this.reportBlocked || this.state.messages !== messages || !messages.includes(chart)) {
                return;
            }
            this.reportMessage("assistant", note || _t("I have explained the chart above."), {}, mounted);
            if (note) {
                return;
            }
            // Let the stream render and finish its usual bottom scroll first.
            setTimeout(() => {
                if (this._chatIsCurrent(version) && turn === this.reportTurn && !this.reportBlocked && this.state.messages.includes(chart)) {
                    const explanation = this.chatBodyRef.el?.querySelector(
                        `[data-par-chart-id="${chart.id}"]`
                    );
                    explanation?.scrollIntoView({ block: "nearest" });
                }
            }, 120);
        },

        askReport(text, spoken = false, bubble, work) {
            const id = this.report.page?.report_id;
            return this.loadReport("rpc_ask", id ? [text, id] : [text], spoken, bubble, work);
        },

        openReport(id) {
            return this.loadReport("rpc_open", [id]);
        },

        refreshReport() {
            return this.loadReport("rpc_refresh", [this.report.page.report_id]);
        },

        explainReport() {
            const page = this.report.page;
            if (page && !page.hidden && !page.stale && !this.report.pending) {
                return this.loadReport("rpc_explain", [page.report_id, null]);
            }
        },

        async loadReport(method, args, spoken, bubble, work) {
            if (!work && (this.reportBlocked || this.state.isLoading || this.state.switchingChat)) return;
            const addsTurn = method === "rpc_explain" || method === "rpc_ask";
            if (!work && addsTurn && this.constructor.embedded) {
                this.state.isLoading = true;
                const version = this._chatVersion;
                try {
                    return await this._runAnswer((started) => this.loadReport(method, args, spoken, bubble, started));
                } finally {
                    if (this._chatIsCurrent(version)) this.state.isLoading = false;
                }
            }
            const version = work?.version ?? this._chatVersion;
            const show = !work || work.visible();
            const turn = show ? ++this.reportTurn : null;
            const ownsPanel = () => show && this._chatIsCurrent(version)
                && turn === this.reportTurn && !this.reportChatUnmounted;
            const current = () => ownsPanel() && (!work || work.visible());
            if (show) {
                this.props.helper?.collapseWindow?.();
                this.state.isLoading = true;
                this.report.pending = method;
                this.report.error = "";
            }
            const explain = method === "rpc_explain";
            try {
                if (addsTurn && !work && (!await this._ensureSession(version) || !current())) return;
                if (addsTurn && current()) {
                    this._stopSpeaking?.();
                    this._dropKeptAudio?.();
                    this._collapseContext?.();
                    if (!full) this.state.voiceHint = this.state.voiceError = "";
                    this.state.showSuggestions = false;
                    if (!explain && (!bubble || !this.state.messages.includes(bubble))) {
                        this.reportMessage("user", args[0], { spoken: !!spoken });
                    }
                }
                const session = work?.id || this.state.sessionId;
                const sent = addsTurn ? [args[0], args[1] ?? null, session] : args;
                const result = await this.reportCall(method, sent, undefined, work);
                if (!current() || this.reportBlocked) return;
                // Only an answer that is still wanted may name the chat: a
                // late one must not bring back a chat the person just cleared.
                if (addsTurn && result.session_id) {
                    this.state.sessionId = result.session_id;
                }
                if (!result.ok) {
                    this.reportRefusal(result.messages);
                    return;
                }
                // Only the checked workshop document is markup. Keep its
                // identity across typing, drawer updates and download polls.
                this.report.page = result.hidden
                    ? { report_id: result.report_id, hidden: true, notes: result.notes }
                    : { ...result, html: markup(result.html), focusInsights: explain && result.explained };
                const explained = result.explained && !result.hidden;
                if (explain && explained) {
                    this.reportMessage("user", this.reportLabels.explain);
                }
                if (method === "rpc_ask" || (explain && explained)) {
                    let text;
                    if (result.hidden) {
                        text = result.notes.join("\n");
                    } else if (explained) {
                        text = _t("I have explained your report: %s", result.title);
                    } else {
                        text = _t("Your report is ready: %s", result.title);
                    }
                    this.reportMessage("assistant", text, { reportId: result.report_id });
                }
            } catch {
                if (current()) {
                    this.reportRefusal([_t("I could not get the report. Please try again.")]);
                }
            } finally {
                if (ownsPanel()) {
                    this.report.pending = "";
                    this.state.isLoading = false;
                }
            }
        },
    };
}

// Desk copies the inherited component list onto the embedded class.
for (const Chat of [AiInsightChat, AiInsightChatFull, AiInsightChatEmbedded]) {
    Chat.components = { ...Chat.components, ReportPage };
}
for (const Chat of [AiInsightChat, AiInsightChatFull]) {
    patch(Chat.prototype, reportChat(Chat === AiInsightChatFull));
}

patch(AiInsightChatFull.prototype, {
    _loadHistory() {
        this._historyReady = super._loadHistory(...arguments);
        return this._historyReady;
    },
});

patch(AiInsightChat.prototype, {
    closePanel() {
        this.finishReportCheck?.(false);
        return super.closePanel(...arguments);
    },

    togglePanel() {
        if (this.state.isOpen) {
            this.finishReportCheck?.(false);
        }
        return super.togglePanel(...arguments);
    },
});

patch(AiInsightChatEmbedded.prototype, {
    setup() {
        super.setup(...arguments);
        useEffect((blocked) => {
            if (blocked && (this.report.page || this.report.pending || this.chartTurnPending)) {
                this.closeReport();
            }
        }, () => [this.reportBlocked]);
    },

    // Check before the guide can claim a typed question or suggestion.
    _routeAndDispatch(text, options) {
        if (this.reportBlocked) {
            return super._routeAndDispatch(...arguments);
        }
        return this.routeReport(text, options.spoken, (work) => super._routeAndDispatch(text, { ...options, work }), true);
    },

    async _loadHistory() {
        const chat = await super._loadHistory(...arguments);
        for (const message of chat.messages) restoreReport(message);
        return chat;
    },
});
