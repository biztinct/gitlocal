import { check, load, summary } from "../../pb_payai_actions/tests/js/harness.mjs";

try {
    const { AiInsightChatEmbedded } = await load("@pb_payroll_ai_insights/components/ai_insight_chat/ai_insight_chat");
    const saved = { id: 42, kind: "marker" };
    const local = { id: "c42", role: "assistant" };
    const chat = new AiInsightChatEmbedded();
    chat.state = { messages: [saved, local] };

    check(chat.findTurn("42") === saved && saved.id === 42, "A drawer string id finds the saved numeric turn");
    check(chat.findTurn(42) === saved, "The numeric id still finds the saved turn");
    check(chat.findTurn("c42") === local && chat.findTurn("43") === null,
        "Local ids still work and absent turns return null");
} finally {
    summary();
}
