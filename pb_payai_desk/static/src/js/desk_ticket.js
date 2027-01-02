/** @odoo-module **/
/** PAYAI DESK P3 — the way from a case into the Helpdesk's own Add Ticket form. */
import { user } from "@web/core/user";
import { hubPlace } from "@pb_hub/js/hub_place";
import { openDesk } from "@pb_helpdesk/report";

/** Where the person was, in menu words. Never a record's name. */
export function screenPath(action) {
    const hub = hubPlace.tag && action && hubPlace.tag === action.tag ? hubPlace : null;
    const lens = hub ? (hub.lenses || []).find((item) => item.key === hub.lens) : null;
    const workspace = document.querySelector(".pb-nav-item.active");
    const module = (hub && hub.hubLabel) || (workspace && workspace.title) || "Payobook";
    return [module, (lens && lens.label) || (action && action.name) || module].map(String);
}

/** {raiseTicket, company, …} for the company this person works in now. */
export async function ticketRights() {
    const id = ((user.context || {}).allowed_company_ids || [])[0];
    const answer = await fetch("/my/helpdesk/access" + (id ? "?cid=" + id : ""));
    if (!answer.ok) {
        throw new Error("helpdesk access");
    }
    return answer.json();
}

/** Is this message the news that THIS form saved THIS case's ticket? Any page or
 *  frame can post to a window, so both the sender and its address must be right. */
export function isCreated(event, frame, caseId, origin) {
    const data = event.data;
    return Boolean(frame && frame.contentWindow && event.source === frame.contentWindow
        && event.origin === origin && data && data.type === "pb-desk-created" && data.reference
        && Number(data.case_id) === caseId);
}

/** Opens the form. `onCreated({reference, reply})` once, when it is saved. */
export function openTicketForm({ company, path, prefill, caseId, onUnavailable, onCreated }) {
    if (document.querySelector(".pbd-frame")) {
        return false;                                   // one form at a time
    }
    const origin = window.location.origin;
    let frame = null;
    const stop = () => window.removeEventListener("message", heard);
    function heard(event) {
        if (isCreated(event, frame, caseId, origin)) {
            stop();
            onCreated({ reference: String(event.data.reference), reply: Boolean(event.data.reply) });
        } else if (frame && !frame.isConnected) {
            stop();
        }
    }
    window.addEventListener("message", heard);
    openDesk(`/my/helpdesk?view=report&cid=${company}`, path, () => {
        stop();
        onUnavailable();
    }, prefill);
    frame = document.querySelector(".pbd-frame");
    return true;
}

export function openTickets(company) {
    window.open("/my/helpdesk?view=tickets" + (company ? "&cid=" + company : ""), "_blank", "noopener");
}
