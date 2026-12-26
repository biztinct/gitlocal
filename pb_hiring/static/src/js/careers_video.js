/** @odoo-module **/

// The submit event follows native validation and also covers the Enter key.
document.addEventListener("submit", (event) => {
    const form = event.target;
    if (event.defaultPrevented || !form.matches('[data-pc-section="pool"] form')) return;
    const button = form.querySelector('button[type="submit"]');
    if (button.disabled) {
        event.preventDefault();
        return;
    }
    button.disabled = true;
    button.dataset.pcSending = "1";
});

// Browsers can restore the submitted form, including its disabled button, on Back.
window.addEventListener("pageshow", () => {
    for (const button of document.querySelectorAll("button[data-pc-sending]")) {
        button.disabled = false;
        delete button.dataset.pcSending;
    }
});

// No player, external thumbnail or connection until the visitor asks to play.
document.addEventListener("click", (event) => {
    const button = event.target.closest("[data-careers] button[data-pc-player]");
    if (!button || button.disabled) return;
    const { pcPlayer: service, pcCode: code } = button.dataset;
    let src;
    if (service === "youtube" && /^[a-zA-Z0-9_-]{11}$/.test(code)) {
        src = "https://www.youtube-nocookie.com/embed/" + code;
    } else if (service === "vimeo" && /^[1-9][0-9]{0,11}$/.test(code)) {
        src = "https://player.vimeo.com/video/" + code;
    } else {
        return;
    }
    const frame = document.createElement("iframe");
    frame.title = button.textContent.trim();
    frame.allowFullscreen = true;
    frame.allow = "autoplay; fullscreen";
    frame.src = src + "?autoplay=1";
    button.replaceWith(frame);
    frame.focus();
});
