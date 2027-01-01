// Keep the other Start pack forms (including unsaved choices) in place.
document.addEventListener("submit", async (event) => {
    const form = event.target;
    const section = form.closest("#pay");
    if (!section || !event.submitter || !window.fetch) return;
    event.preventDefault();
    if (section.getAttribute("aria-busy") === "true") return;
    const body = new FormData(form);
    if (event.submitter.name) body.set(event.submitter.name, event.submitter.value);
    const error = section.querySelector(".cs-pay-error");
    const busy = section.querySelector(".cs-pay-busy");
    const message = section.querySelector(".cs-pay-message").content.textContent;
    error.hidden = true;
    error.textContent = "";
    busy.hidden = false;
    section.setAttribute("aria-busy", "true");
    const controls = section.querySelectorAll("button,input");
    controls.forEach(el => el.disabled = true);
    try {
        // The buttons named "action" hide the form's action property.
        const response = await fetch(form.getAttribute("action"), {method: "POST", body, cache: "no-store"});
        const page = new DOMParser().parseFromString(await response.text(), "text/html");
        const next = page.querySelector("#pay");
        if (response.ok && next) {
            section.replaceWith(next);
            const target = Array.from(next.querySelectorAll(".cs-pay-month")).find(
                row => row.elements.namedItem("item")?.value === body.get("item"));
            (target || next).querySelector("input:not([type=hidden])")?.focus();
        } else {
            const issue = page.querySelector("main [role=alert]:not([hidden])");
            error.textContent = next && issue ? issue.textContent : message;
            error.hidden = false;
        }
    } catch {
        error.textContent = message;
        error.hidden = false;
    } finally {
        controls.forEach(el => el.disabled = false);
        busy.hidden = true;
        section.removeAttribute("aria-busy");
    }
});
