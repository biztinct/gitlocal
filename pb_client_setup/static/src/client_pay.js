// Only the server may decide whether this contact can see individual figures.
async function refreshPayCard(event) {
    const card = event.target.closest("#client-pay");
    if (!card) return;
    const link = event.target.closest("a");
    if (event.type === "click" && !link) return;
    event.preventDefault();
    if (card.ariaBusy === "true") return;
    card.ariaBusy = "true";
    try {
        const response = await fetch(link ? link.href : event.target.action, {
            method: link ? "GET" : "POST", body: link ? null : new FormData(event.target),
            headers: {"X-Pay-Card": "1"}, cache: "no-store",
        });
        const next = new DOMParser().parseFromString(await response.text(), "text/html").querySelector("#client-pay");
        if (!response.ok || !next) throw new Error();
        card.replaceWith(next);
        next.focus();
    } catch {
        card.ariaBusy = "false";
        if (!card.querySelector("[role=alert]")) card.append(card.querySelector("template").content.cloneNode(true));
    }
}
document.addEventListener("submit", refreshPayCard);
document.addEventListener("click", refreshPayCard);
