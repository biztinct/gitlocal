/** @odoo-module **/
import { openDesk } from "./report";
document.addEventListener("click", (event) => {
    const link = event.target.closest?.("[data-pbd-report]");
    if (!link || event.ctrlKey || event.metaKey) return;
    event.preventDefault();
    const section = document.querySelector(".pbwh-nav [aria-current=page]")?.textContent;
    // Portal breadcrumbs can contain a private request title or reference.
    // Use only the template's page key, never the record or address bar.
    const key = link.dataset.pbdPage;
    const pages = {
        expenses_new: "New claim", trip_edit: "Change trip", trips_new: "New trip",
        trips: "Business trips", pbpa_ask: "Company policies", pbpo_list: "Policies",
        my_tax: "Tax details", taxsheet: "Tax sheet", company_wall: "The wall",
    };
    const page = /^[a-z]+(_[a-z]+)*$/.test(key || "") && key !== "home"
        ? (pages[key] || key[0].toUpperCase() + key.slice(1).replaceAll("_", " ")) : "";
    openDesk(link.href, ["Employee portal", section || "My Payobook", page]);
});
