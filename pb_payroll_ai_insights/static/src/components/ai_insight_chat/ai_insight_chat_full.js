/** @odoo-module **/

import { Component, useState, useRef, onMounted, onWillUnmount } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { user } from "@web/core/user";
import { rpc } from "@web/core/network/rpc";
import { _t } from "@web/core/l10n/translation";
import { ChatChart } from "../chart_renderer/chart_renderer";
import { AiInsightChat, hasMoreThanWords, isEmptyAnswer, markerOf, richBlocks } from "./ai_insight_chat";

/**
 * AiInsightChatFull — Full-page PayAI chat client action.
 * Provides a larger workspace for deep analysis with charts.
 */
export class AiInsightChatFull extends Component {
    static template = "pb_payroll_ai_insights.AiInsightChatFull";
    static components = { ChatChart };

    setup() {
        this.action = useService("action");
        this.notification = useService("notification");
        this._chatVersion = 0;
        onWillUnmount(() => { this._chatVersion++; });
        this.chatBodyRef = useRef("chatBody");
        this.inputRef = useRef("chatInput");

        this.state = useState({
            isLoading: false,
            messages: [],
            inputText: "",
            sessionId: null,
            showSuggestions: true,
        });

        // LEARN REFRESH step 5 — no emoji (design system), and translatable.
        this.suggestions = [
            _t("Show me salary distribution by department"),
            _t("What is the total headcount?"),
            _t("Overtime costs for the last 3 months"),
            _t("Total payroll cost trend"),
            _t("Compare department payroll costs"),
            _t("Show deduction breakdown this month"),
        ].map(String);

        onMounted(() => {
            this._historyReady = this._loadHistory();
            if (this.inputRef.el) {
                this.inputRef.el.focus();
            }
        });
    }

    onInputKeydown(ev) {
        if (ev.key === "Enter" && !ev.shiftKey) {
            ev.preventDefault();
            this.sendMessage();
        }
    }

    onInputChange(ev) {
        this.state.inputText = ev.target.value;
    }

    async sendSuggestion(text) {
        this.state.inputText = text;
        this.state.showSuggestions = false;
        await this.sendMessage();
    }

    async sendMessage() {
        const text = this.state.inputText.trim();
        if (!text || this.state.isLoading || this.state.switchingChat) return;
        const version = this._chatVersion;
        if (!await this._ensureSession(version) || this.state.isLoading) return;

        this.state.messages.push({
            role: "user",
            content: text,
            chart: null,
            insights: [],
            timestamp: new Date().toISOString(),
        });
        if (this.state.inputText.trim() === text) this.state.inputText = "";
        this.state.showSuggestions = false;
        this.state.isLoading = true;
        this._scrollToBottom();

        try {
            const result = await rpc("/web/dataset/call_kw", {
                model: "payroll.ai.conversation",
                method: "rpc_send_message",
                args: [text, this.state.sessionId],
                kwargs: { context: { ...(user.context || {}) } },
            });

            if (!this._chatIsCurrent(version)) return;
            this.state.sessionId = result.session_id || this.state.sessionId;

            this.state.messages.push({
                id: result.message_id,
                role: "assistant",
                content: result.response || "",
                chart: result.chart || null,
                drillDownModel: result.drilldown_model || "",
                drillKind: result.drilldown_kind || "",
                drillKeys: result.drilldown_keys || {},
                insights: result.insights || [],
                followUpQuestions: result.follow_up_questions || [],
                intent: result.intent || "",
                timestamp: new Date().toISOString(),
            });
        } catch (error) {
            if (!this._chatIsCurrent(version)) return;
            console.error("PayAI error:", error);
            this.state.messages.push({
                role: "assistant",
                content: "Sorry, I encountered an error. Please check PayAI configuration.",
                chart: null,
                insights: [],
                timestamp: new Date().toISOString(),
            });
        }

        this.state.isLoading = false;
        this._scrollToBottom();
    }

    _chatIsCurrent(version) {
        return this._chatVersion === version;
    }

    _ensureSession(version) {
        return AiInsightChat.prototype._ensureSession.call(this, version);
    }

    _chatRpc(method, args, kwargs) {
        return AiInsightChat.prototype._chatRpc.call(this, method, args, kwargs);
    }

    async clearHistory() {
        if (this.state.switchingChat) return;
        const version = ++this._chatVersion;
        this.state.switchingChat = true;
        this.state.isLoading = false;
        const draft = this.state.inputText;
        this.state.inputText = "";
        this.inputRef.el?.focus();
        try {
            const result = await rpc("/web/dataset/call_kw", {
                model: "payroll.ai.conversation",
                method: "rpc_start_chat",
                args: [],
                kwargs: { context: { ...(user.context || {}) } },
            });
            if (!this._chatIsCurrent(version)) return;
            if (!result?.session_id) throw new Error("No chat session");
            this.state.messages = [];
            this.state.sessionId = result.session_id;
            this.state.showSuggestions = true;
            this.inputRef.el?.focus();
            this.notification.add(_t("Chat cleared. You can find it in Past chats."), { type: "info" });
        } catch {
            if (this._chatIsCurrent(version)) {
                if (!this.state.inputText) this.state.inputText = draft;
                this.notification.add(_t("Could not clear the chat. Try again."), { type: "warning" });
            }
        } finally {
            if (this._chatIsCurrent(version)) this.state.switchingChat = false;
        }
    }

    openDashboard() {
        this.action.doAction("pb_payroll_ai_insights.action_payai_dashboard");
    }

    async _loadHistory() {
        const version = this._chatVersion;
        try {
            const result = await rpc("/web/dataset/call_kw", {
                model: "payroll.ai.conversation",
                method: "rpc_get_history",
                args: [this.state.sessionId],
                kwargs: { context: { ...(user.context || {}) } },
            });
            if (this._chatIsCurrent(version) && result.session_id) {
                this.state.sessionId = result.session_id;
                // ONECHAT — the helper's markers (a guide answer, a practice
                // turn, a note shown in the helper chat) are the helper's
                // record of its own turns, not PayAI replies: this page does
                // not draw them (it has no guide to show them again).
                this.state.messages = (result.messages || []).filter((m) => !markerOf(m));
                if (this.state.messages.length > 0) {
                    this.state.showSuggestions = false;
                    this._scrollToBottom();
                }
            }
        } catch (error) {
            console.error("Load history error:", error);
        }
    }

    _scrollToBottom() {
        setTimeout(() => {
            if (this.chatBodyRef.el) {
                this.chatBodyRef.el.scrollTop = this.chatBodyRef.el.scrollHeight;
            }
        }, 100);
    }

    /** A PayAI answer as the safe block tree the RichText template draws. */
    brandText(text) {
        return String(text || "").replace(/\bodoo\b/gi, "Payobook");
    }

    richOf(text, msg) {
        if (isEmptyAnswer(text) && hasMoreThanWords(msg)) return [];
        return richBlocks(this.brandText(isEmptyAnswer(text) ? _t("I do not have an answer for that") : text));
    }

    formatTimestamp(ts) {
        if (!ts) return "";
        try {
            return new Date(ts).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
        } catch {
            return "";
        }
    }
}

// Register as client action
registry.category("actions").add("payai_chat_full", AiInsightChatFull);
