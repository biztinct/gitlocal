/** @odoo-module **/
export function openDesk(url, module, screen, onUnavailable) {
    if (document.querySelector(".pbd-frame")) return;
    const frame = document.createElement("iframe");
    frame.className = "pbd-frame";
    frame.title = "New support ticket";
    frame.dataset.module = module.slice(0, 100);
    frame.dataset.screen = screen.slice(0, 120);
    frame.setAttribute("data-html2canvas-ignore", "true");
    frame.allow = "display-capture 'self'";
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
