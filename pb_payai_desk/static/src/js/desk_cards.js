/** @odoo-module **/
/**
 * PAYAI DESK P3 — the Desk's cards, as strings for the chat's one stream.
 * Pure: a card (desk_case.js) in, HTML out. Every value is escaped. Every
 * control is `data-act="c-desk"` + `data-key` (ledger C2), handled in
 * desk_coach.js.
 *
 * MINIFIER: never a plain space after a closing brace in a template: use SP.
 */
import { esc, ic } from "@pb_learn/engine/runtime";
import { say } from "./desk_words";

const SP = " ";

function button(key, words, { icon = "", cls = "", i = "" } = {}) {
    return `<button type="button" class="lrn-btn sm${cls ? SP + cls : ""}" data-act="c-desk" data-key="${key}"${
        i === "" ? "" : SP + `data-i="${i}"`}>${icon ? ic(icon) : ""}<span>${esc(words)}</span></button>`;
}

function link(key, words) {
    return `<button type="button" class="pdesk-link" data-act="c-desk" data-key="${key}">${esc(words)}</button>`;
}

/** `ui`: {lang, busy, live(card), solid(card), ticket}. `ticket`: the number already
 *  raised for the open record. "" = nothing to draw. */
export function deskCardHTML(card, ui) {
    const t = (key, vars) => say(key, ui.lang, vars);
    const draw = { look: lookHTML, ask: askHTML, refused: refusedHTML, stuck: stuckHTML, ticket: ticketHTML }[card && card.type];
    return draw ? draw(card, ui, t) : "";
}

/** The ready-made questions a card carries, as buttons. */
function questionsHTML(card, ui) {
    const all = (card.questions || []).map((q, i) => `<button type="button" class="lrn-cq" data-act="c-desk"
        data-key="ask" data-i="${i}"${ui.busy ? " disabled" : ""}>${ic("help-circle")}<span>${esc(q)}</span></button>`).join("");
    return all ? `<div class="pdesk-qs">${all}</div>` : "";
}

/** Under a question nothing was matched to: what can be answered here. */
function othersHTML(card, ui, t) {
    const ready = ui.live(card) ? questionsHTML(card, ui) : "";
    return ready ? `<p class="pdesk-sub">${esc(t(card.about))}</p>${ready}` : "";
}

// ------------------------------------------------------------------ Looking at
function lookHTML(card, ui, t) {
    if (card.state !== "ok") {
        const error = card.state === "error";
        const words = { no_access: "noAccess", gone: "gone", unknown: "unknown" }[card.state];
        return `<section class="pdesk-card" role="status">
            <p class="pdesk-head">${esc(error ? t("failed") : card.text || t(words))}</p>
            ${error ? `<div class="pdesk-go">${button("look-again", t("retry"), { icon: "rotate-ccw" })}</div>`
                : `<p class="pdesk-sub">${esc(t("wayOn"))}</p>`}</section>`;
    }
    if (!ui.live(card)) {
        return `<p class="pdesk-quiet">${ic("crosshair")}<span>${esc(t("lookedAt", { title: card.title }))}</span></p>`;
    }
    const ready = questionsHTML(card, ui);
    return `<section class="pdesk-card" aria-label="${esc(t("lookingAt"))}">
        <p class="pdesk-cap">${ic("crosshair")}<span>${esc(t("lookingAt"))}</span></p>
        ${card.picture ? `<img class="pdesk-pic" src="${esc(card.picture)}" alt="${esc(t("pictureAlt"))}">` : ""}
        <p class="pdesk-head">${esc(card.title)}</p>
        ${card.factsLine ? `<p class="pdesk-sub">${esc(card.factsLine)}</p>` : ""}
        ${ui.ticket ? raisedHTML(card, ui, t) : ""}
        ${ready}
        <p class="pdesk-sub">${esc(t(ready ? "orType" : "typeBelow"))}</p></section>`;
}

// ------------------------------------------------------------------- an answer
function askHTML(card, ui, t) {
    if (card.stage === "other") {
        return "";                  // a lesson or the one quiet card takes its place
    }
    if (card.stage === "stopped") {
        return `<p class="pdesk-quiet">${esc(t("stopped"))}</p>`;
    }
    if (card.stage === "error") {
        return `<section class="pdesk-card" role="status"><p class="pdesk-head">${esc(t("failed"))}</p>
            ${ui.live(card) ? `<div class="pdesk-go">${button("retry", t("retry"), { icon: "rotate-ccw" })}</div>` : ""}</section>`;
    }
    if (card.stage === "reading") {
        return `<div class="pdesk-checks" role="status"><p><i class="pdesk-spin" aria-hidden="true"></i><span>${
            esc(t("reading"))}</span></p></div>`;
    }
    const a = card.answer;
    const checks = a.checks.slice(0, card.ticked).map((label, i) => {
        const fresh = card.last === "check" && i === card.ticked - 1;
        return `<p class="${fresh ? "pdesk-in" : ""}">${ic("check")}<span>${esc(label)}</span></p>`;
    }).join("");
    const list = checks ? `<div class="pdesk-checks">${checks}</div>` : "";
    return card.stage === "done" ? list + answerHTML(card, a, ui, t) : list;
}

function answerHTML(card, a, ui, t) {
    const live = ui.live(card);
    const fresh = card.last === "answer" ? SP + "pdesk-in" : "";
    const limit = a.limitHit ? `<p class="pdesk-sub">${esc(t("limitHit"))}</p>` : "";
    const head = `<p class="pdesk-head">${esc(a.state === "unsure" ? t("unsure") : a.headline)}</p>`;
    if (a.state === "answer") {
        return `<section class="pdesk-card${fresh}">${head}${factsHTML(card, a, t)}${limit}${helpedHTML(card, ui, t)}</section>${
            card.offer && live ? offerHTML(card, ui, t) : ""}`;
    }
    if (a.state === "setup") {
        return `<section class="pdesk-card${fresh}">${head}<p class="pdesk-sub">${esc(t("setup"))}</p>${limit}${
            live ? raiseHTML(card, ui, t) : ""}</section>`;
    }
    if (a.state === "unsure") {
        return `<section class="pdesk-card${fresh}">${head}${limit}${othersHTML(card, ui, t)}${
            live ? raiseHTML(card, ui, t) : ""}</section>`;
    }
    return `<section class="pdesk-card${fresh}">${head}<p class="pdesk-sub">${esc(t("wayOn"))}</p>${limit}</section>`;
}

function factsHTML(card, a, t) {
    if (!a.facts.length) {
        return "";
    }
    const id = `pdesk-facts-${card.id}`;
    const rows = a.facts.map((f) => `<div><dt>${esc(f.label)}</dt><dd>${esc(f.value)}</dd></div>`).join("");
    return `<button type="button" class="pdesk-fold" data-act="c-desk" data-key="facts" aria-expanded="${card.open}"
        aria-controls="${id}">${ic("search")}<span>${esc(t("found", { n: a.facts.length }))}</span>${ic("chevron-down")}</button>
        <dl class="pdesk-facts" id="${id}"${card.open ? "" : " hidden"}>${rows}</dl>`;
}

function helpedHTML(card, ui, t) {
    if (card.said === "yes") {
        return `<p class="pdesk-glad" role="status">${ic("check-circle")}<span>${esc(t("glad"))}</span></p>`;
    }
    if (card.said || !ui.live(card)) {
        return "";
    }
    // The way to a ticket is there from the start, quiet, beside the two answers.
    const wrong = { denied: "ticketDenied", failed: "ticketFailed" }[card.ticket];
    const way = ui.ticket ? link("helpdesk", t("viewTicket"))
        : card.ticket === "denied" ? ""
        : link("ticket", t(card.ticket === "opening" ? "opening" : wrong ? "retry" : "raise"));
    return `<div class="pdesk-ask"><span>${esc(t("didIt"))}</span>${button("yes", t("yes"))}${button("no", t("no"))}${way}</div>${
        wrong ? `<p class="pdesk-sub" role="alert">${esc(t(wrong))}</p>` : ""}`;
}

// ------------------------------------------------------------------ the ticket
/** D10: nothing matched. One sentence, what can be answered here (P8), and two quiet
 *  ways on: a ticket, or the same question to PayAI with the Desk closed. */
function refusedHTML(card, ui, t) {
    return `<section class="pdesk-card${card.last === "answer" ? SP + "pdesk-in" : ""}" role="status">
        <p class="pdesk-head">${esc(t(card.miss))}</p>${othersHTML(card, ui, t)}${ui.live(card) ? refusedGoHTML(card, ui, t) : ""}</section>`;
}

function refusedGoHTML(card, ui, t) {
    const close = link("ask-payai", t("closeAsk"));
    if (ui.ticket) {
        return `${raisedHTML(card, ui, t)}<div class="pdesk-go">${close}</div>`;
    }
    const wrong = { denied: "ticketDenied", failed: "ticketFailed" }[card.ticket];
    const opening = card.ticket === "opening";
    return `${wrong ? `<p class="pdesk-sub" role="alert">${esc(t(wrong))}</p>` : ""}<div class="pdesk-go">${
        card.ticket === "denied" ? "" : link("ticket", t(opening ? "opening" : wrong ? "retry" : "raise"))}${close}</div>`;
}

function offerHTML(card, ui, t) {
    return `<section class="pdesk-card${card.last === "said" ? SP + "pdesk-in" : ""}">
        <p class="pdesk-head">${esc(t("offer"))}</p>${raiseHTML(card, ui, t)}</section>`;
}

/** The way to a ticket, and the ways it can go wrong. Solid on the newest card
 *  only; a record that has its ticket shows that one first. */
function raiseHTML(card, ui, t) {
    if (ui.ticket) {
        return raisedHTML(card, ui, t);
    }
    if (card.ticket === "denied") {
        return `<p class="pdesk-sub" role="status">${esc(t("ticketDenied"))}</p>`;
    }
    if (card.ticket === "failed") {
        return `<p class="pdesk-sub" role="alert">${esc(t("ticketFailed"))}</p>
            <div class="pdesk-go">${button("ticket", t("retry"), { icon: "rotate-ccw", cls: ui.solid(card) ? "pri" : "" })}</div>`;
    }
    if (card.later || !ui.solid(card)) {
        return stillHTML(card, t);
    }
    const opening = card.ticket === "opening";
    return `<div class="pdesk-go"><button type="button" class="lrn-btn sm pri" data-act="c-desk" data-key="ticket"${
        opening ? " disabled" : ""}>${ic("mail")}<span>${esc(t(opening ? "opening" : "raise"))}</span></button>${
        opening ? "" : link("later", t("notNow"))}</div>`;
}

function raisedHTML(card, ui, t) {
    const failed = { denied: "ticketDenied", failed: "ticketFailed" }[card.ticket];
    return `<div class="pdesk-raised"><p class="pdesk-glad">${ic("check-circle")}<span>${esc(t("ticketRaised", { ref: ui.ticket }))}</span></p>
        <div class="pdesk-go">${button("helpdesk", t("viewTicket"))}${
        link("ticket", t(card.ticket === "opening" ? "opening" : "raiseAnother"))}</div>${
        failed ? `<p class="pdesk-sub" role="alert">${esc(t(failed))}</p>` : ""}</div>`;
}

function stillHTML(card, t) {
    return `<p class="pdesk-still"><span>${esc(t("stuck"))}</span>${
        link("ticket", t(card.ticket === "opening" ? "opening" : "raise"))}</p>`;
}

function stuckHTML(card, ui, t) {
    if (!ui.live(card)) {
        return "";
    }
    return ["denied", "failed"].includes(card.ticket) || ui.ticket ? raiseHTML(card, ui, t) : stillHTML(card, t);
}

function ticketHTML(card, ui, t) {
    return `<section class="pdesk-card pdesk-done" role="status">
        <p class="pdesk-head">${ic("check-circle")}<span>${esc(t(card.reply ? "replyDone" : "ticketDone", { ref: card.reference }))}</span></p>
        <div class="pdesk-go">${button("helpdesk", t("openHelpdesk"))}</div></section>`;
}
