/** @odoo-module **/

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
