/** @odoo-module **/
import { openDesk } from "./report";
document.addEventListener("click", (event) => {
    const link = event.target.closest?.("[data-pbd-report]");
    if (!link || event.ctrlKey || event.metaKey) return;
    event.preventDefault();
    openDesk(link.href, "Employee portal", document.querySelector(".pbwh-nav [aria-current=page]")?.textContent?.trim() || "My Payobook");
});
