/** @odoo-module **/
/**
 * Open Add Ticket over the current screen.
 * `prefill` is optional. Without it the form opens empty, as always.
 *   {text, payai: {case_id, record, found, tried: [text], conversation: [{who, text}]},
 *    pictures: [{blob, label, note}]}
 * Pass only what the person has already seen. The fix never goes through the browser:
 * the server adds it for the support team from case_id (`pb.desk._desk_support_note`).
 * After a ticket is saved the frame posts {type: "pb-desk-created", case_id, reference, reply}
 * to this window, while the frame is still open. Before using it, check BOTH
 *   event.origin === window.location.origin
 *   event.source === frame.contentWindow, with frame = document.querySelector(".pbd-frame")
 */
export function openDesk(url, path, onUnavailable, prefill) {
    if (document.querySelector(".pbd-frame")) return;
    const frame = document.createElement("iframe");
    frame.className = "pbd-frame";
    frame.title = "New support ticket";
    const labels = path.filter(Boolean).map(label => String(label).trim().replace(/\s+/g, " "))
        .filter((label, i, all) => label && label !== all[i - 1]);
    frame.dataset.module = labels[0].slice(0, 100);
    frame.dataset.screen = labels.at(-1).slice(0, 120);
    frame.dataset.navigation = labels.map(label => label.slice(0, 120)).join(" › ").slice(0, 500);
    frame.setAttribute("data-html2canvas-ignore", "true");
    frame.allow = "display-capture 'self'";
    // Pictures travel as Blobs in memory. The page policy blocks data: requests in the frame.
    if (prefill) frame.prefill = prefill;
    frame.src = url;
    const restore = document.activeElement;
    const close = () => {
        frame.remove();
        window.removeEventListener("message", receive);
        restore?.focus?.();
    };
    function receive(event) {
        if (event.origin === location.origin && event.source === frame.contentWindow && event.data === "pb-desk-close") close();
    }
    window.addEventListener("message", receive);
    frame.addEventListener("load", () => {
        if (!frame.contentDocument?.querySelector("#desk-token")) {
            close();
            if (onUnavailable) onUnavailable();
            else {
                const status = document.querySelector(".pbd-links [role=alert]");
                if (status) status.textContent = "Could not open Add Ticket. Check your access or sign in again.";
            }
        }
    });
    document.body.append(frame);
    frame.focus();
}
