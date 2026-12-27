/** @odoo-module **/
/**
 * PAYAI DESK P3 — every word the Desk itself puts on screen, in both languages.
 * Pairs, not `_t`: the drawer has its own language switch, so its cards follow
 * the drawer (`RT.lang`) and the top bar follows the person's own language.
 * Sentences about a record (titles, reasons, checks) come from the server.
 *
 * D7: no word here may say that PayAI knows a fix.
 */
export const WORDS = {
    desk: { en: "PayAI Desk", vi: "PayAI Desk" },
    switchTitle: { en: "Ask why about a record", vi: "Hỏi vì sao về một hồ sơ" },
    hintRow: { en: "Press the round button on a record to ask why.", vi: "Bấm nút tròn trên một hồ sơ để hỏi vì sao." },
    hintForm: { en: "Open PayAI to ask about this record.", vi: "Mở PayAI để hỏi về hồ sơ này." },
    hintNone: { en: "PayAI has no answers for this screen yet.",
                vi: "PayAI chưa có câu trả lời cho màn hình này." },
    raiseScreen: { en: "Raise a ticket about this screen", vi: "Gửi yêu cầu hỗ trợ về màn hình này" },
    gotIt: { en: "Close this tip", vi: "Đóng gợi ý này" },
    askDesk: { en: "Ask PayAI Desk", vi: "Hỏi PayAI Desk" },
    askRow: { en: "Ask PayAI Desk about this row", vi: "Hỏi PayAI Desk về dòng này" },
    askRecord: { en: "Ask about this record", vi: "Hỏi về hồ sơ này" },
    lookingAt: { en: "Looking at", vi: "Đang xem" },
    lookedAt: { en: "Looked at: {title}", vi: "Đã xem: {title}" },
    pictureAlt: { en: "Picture of the record", vi: "Ảnh chụp hồ sơ" },
    orType: { en: "Or type your own question below.", vi: "Hoặc nhập câu hỏi của bạn ở bên dưới." },
    typeBelow: { en: "Type your question below.", vi: "Nhập câu hỏi của bạn ở bên dưới." },
    askingAbout: { en: "Asking about:", vi: "Đang hỏi về:" },
    stopAsking: { en: "Stop asking about this record", vi: "Thôi hỏi về hồ sơ này" },
    placeholder: { en: "Ask about this record…", vi: "Hỏi về hồ sơ này…" },
    meter: { en: "{used} of {limit} Desk questions used this month", vi: "Đã dùng {used}/{limit} câu hỏi Desk trong tháng này" },
    reading: { en: "Reading this record…", vi: "Đang đọc hồ sơ này…" },
    found: { en: "What I found ({n})", vi: "Những gì tôi tìm thấy ({n})" },
    didIt: { en: "Did this answer it?", vi: "Câu trả lời này đã đủ chưa?" },
    yes: { en: "Yes", vi: "Rồi" },
    no: { en: "No", vi: "Chưa" },
    glad: { en: "Glad that helped.", vi: "Rất vui vì đã giúp được bạn." },
    setup: { en: "This needs a set-up change by the support team.", vi: "Việc này cần đội hỗ trợ thay đổi phần thiết lập." },
    offer: { en: "Shall I raise a ticket? I will include your question and the pictures.",
             vi: "Tôi gửi yêu cầu hỗ trợ nhé? Tôi sẽ kèm câu hỏi của bạn và các ảnh chụp." },
    raise: { en: "Raise a ticket", vi: "Gửi yêu cầu hỗ trợ" },
    notNow: { en: "Not now", vi: "Để sau" },
    stuck: { en: "Still stuck?", vi: "Vẫn chưa xong?" },
    unsure: { en: "I am not sure. I could not find a clear answer in the records I am allowed to read.",
              vi: "Tôi chưa chắc. Tôi không tìm thấy câu trả lời rõ ràng trong các hồ sơ tôi được phép đọc." },
    onlyThis: { en: "PayAI could not match your question to this record. While the Desk is open, PayAI only looks at this record.",
                vi: "PayAI chưa tìm được câu trả lời khớp với câu hỏi của bạn trong hồ sơ này. Khi Desk đang mở, PayAI chỉ xem hồ sơ này." },
    aiOff: { en: "AI is not switched on for you here, so PayAI only understands common questions. It could not match this one.",
             vi: "AI chưa được bật cho bạn ở đây, nên PayAI chỉ hiểu các câu hỏi thường gặp. PayAI chưa hiểu được câu hỏi này." },
    aiFailed: { en: "The AI did not answer this time. Please ask again in a moment.",
                vi: "Lần này AI không trả lời. Vui lòng hỏi lại sau ít phút." },
    aiLimit: { en: "You have used this month's Desk questions, so PayAI only understands common questions now. It could not match this one.",
               vi: "Bạn đã dùng hết câu hỏi Desk của tháng này, nên hiện PayAI chỉ hiểu các câu hỏi thường gặp. PayAI chưa hiểu được câu hỏi này." },
    canAnswerPerson: { en: "I can answer these about this person:", vi: "Tôi có thể trả lời những câu này về người này:" },
    canAnswerContract: { en: "I can answer these about this contract:", vi: "Tôi có thể trả lời những câu này về hợp đồng này:" },
    canAnswer: { en: "I can answer these about this request:", vi: "Tôi có thể trả lời những câu này về yêu cầu này:" },
    closeAsk: { en: "Close the Desk and ask PayAI", vi: "Đóng Desk và hỏi PayAI" },
    limitHit: { en: "You have used this month's Desk questions. I answered from my ready-made checks.",
                vi: "Bạn đã dùng hết câu hỏi Desk của tháng này. Tôi trả lời dựa trên các bước kiểm tra có sẵn." },
    noAccess: { en: "You are not allowed to see this record.", vi: "Bạn không được phép xem hồ sơ này." },
    gone: { en: "This record is no longer there.", vi: "Hồ sơ này không còn nữa." },
    unknown: { en: "PayAI cannot explain this kind of record yet.", vi: "PayAI chưa giải thích được loại hồ sơ này." },
    wayOn: { en: "Pick another record, or type any question below.", vi: "Hãy chọn hồ sơ khác, hoặc nhập câu hỏi bất kỳ ở bên dưới." },
    failed: { en: "That did not work. Try again.", vi: "Chưa thực hiện được. Hãy thử lại." },
    retry: { en: "Try again", vi: "Thử lại" },
    stopped: { en: "You stopped this question.", vi: "Bạn đã dừng câu hỏi này." },
    opening: { en: "Opening…", vi: "Đang mở…" },
    ticketFailed: { en: "The Helpdesk could not be opened. Try again.", vi: "Chưa mở được Hỗ trợ. Hãy thử lại." },
    ticketDenied: { en: "Your account cannot create tickets. Please ask your HR team.",
                    vi: "Tài khoản của bạn không thể gửi yêu cầu hỗ trợ. Vui lòng hỏi phòng nhân sự." },
    ticketDone: { en: "Ticket #{ref} created. You will see the reply in Helpdesk.",
                  vi: "Đã tạo yêu cầu hỗ trợ #{ref}. Bạn sẽ thấy câu trả lời trong Helpdesk." },
    replyDone: { en: "Added to ticket #{ref}. You will see the reply in Helpdesk.",
                 vi: "Đã thêm vào yêu cầu hỗ trợ #{ref}. Bạn sẽ thấy câu trả lời trong Helpdesk." },
    ticketRaised: { en: "Ticket #{ref} raised", vi: "Đã gửi yêu cầu hỗ trợ #{ref}" },
    viewTicket: { en: "View ticket", vi: "Xem yêu cầu hỗ trợ" },
    raiseAnother: { en: "Raise another ticket", vi: "Gửi yêu cầu hỗ trợ khác" },
    openHelpdesk: { en: "Open Helpdesk", vi: "Mở Helpdesk" },
    picRecord: { en: "The record", vi: "Hồ sơ" },
    picScreen: { en: "The whole screen", vi: "Toàn màn hình" },
};

/** `lang`: "vi", or anything else for English. */
export function say(key, lang, vars) {
    const pair = WORDS[key];
    const text = pair ? pair[lang === "vi" ? "vi" : "en"] : key;
    return text.replace(/\{(\w+)\}/g, (all, name) => (vars && name in vars ? String(vars[name]) : all));
}
