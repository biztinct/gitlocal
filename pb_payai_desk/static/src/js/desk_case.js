/** @odoo-module **/
/**
 * PAYAI DESK P3 — the Desk's own memory: the switch, the one open case, its
 * pictures and the cards it has drawn. No DOM and no OWL here: what it needs
 * from outside comes in through `deps`, so node tests drive the real thing.
 *
 * WHAT IS KEPT FROM AN ANSWER (D7). `readAnswer` copies the few fields a card
 * may show and drops the rest. A `setup` answer keeps one sentence: whatever
 * else an answer might ever carry never reaches a card, the state or storage.
 *
 * A CASE IS OVER when the person says it helped, a ticket was made, the chip is
 * closed, another row is asked about, or the Desk is switched off. Its cards
 * stay readable in the chat, without buttons.
 *
 * A TICKET IS REMEMBERED (this person, this browser): the same record then says
 * which ticket was raised. The number is always asked from the server again.
 */
const TICK_MS = 1200;               // all the check marks together, at most
const STATES = ["answer", "setup", "other", "unsure", "no_access", "gone"];
const REFUSED = ["no_access", "gone", "unknown"];

const text = (value) => (typeof value === "string" ? value : "");
const count = (value) => Math.max(0, Number(value) || 0);
/** The bare number: the words around it say "Ticket #1" everywhere. */
const ticketNo = (value) => String(value || "").trim().replace(/^#+/, "");
const line = (value) => text(value).split(/\s+/).filter(Boolean).join(" ").toLowerCase();
const MOST_TICKETS = 50;

/** Exactly what a card may show. Null when it is not an answer at all. */
export function readAnswer(got) {
    if (!got || !STATES.includes(got.state)) {
        return null;
    }
    const facts = got.state === "answer" && Array.isArray(got.facts) ? got.facts : [];
    return {
        state: got.state,
        headline: text(got.headline),
        checks: (Array.isArray(got.checks) ? got.checks : []).map(text).filter(Boolean),
        limitHit: got.limit_hit === true,
        facts: facts.map((f) => ({ label: text(f && f.label), value: text(f && f.value) })).filter((f) => f.value),
    };
}

/**
 * deps:
 *   state     a reactive object (or a plain one in tests), filled here
 *   call      (method, args) -> promise, on `payai.desk`
 *   store     {get(key), set(key, value)} — this person's own browser memory
 *   take      (el) -> promise of [{key, blob}]
 *   path      () -> [menu words] of the screen on show
 *   words     (key) -> text, for the labels that travel with a ticket
 *   rights, openForm      the Helpdesk (desk_ticket.js)
 *   wait      (ms) -> promise; still() -> true when nothing should move
 *   links     {make(blob), drop(url)}
 */
export class DeskCase {
    constructor(deps) {
        this.deps = deps;
        this.state = Object.assign(deps.state, {
            enabled: false, on: false, subjects: [], used: 0, limit: 0,
            case: null,             // {id, model, resId, title}
            busy: false,            // a question is being answered
            looking: "",            // "model:id" while its pictures are taken
            hint: "",               // the bubble under the switch
            tick: 0,                // goes up when any card changes
        });
        this.pictures = [];         // [{key, blob}] of the open case: in memory only
        this.cards = new Map();
        this.view = null;           // the drawer (desk_coach.js) puts itself here
        this.lastCard = 0;
        this.press = 0;
        this.lastOffer = 0;         // the newest card that offers a ticket: the only solid one
        this.refused = [];          // [{question, why}] PayAI may not answer in this case (D10)
        this.used = null;           // {model, resId} the keyboard goes back to
    }

    bump() {
        this.state.tick += 1;
    }

    card(id) {
        return this.cards.get(id) || null;
    }

    _card(values) {
        this.lastCard += 1;
        const card = Object.assign({ id: this.lastCard, caseId: 0, last: "" }, values);
        this.cards.set(card.id, card);
        return card;
    }

    /** May this card still offer something to press? */
    live(card) {
        return Boolean(card && this.state.case && card.caseId === this.state.case.id);
    }

    /** What a card needs to know to draw itself (desk_cards.js). */
    ui(lang) {
        return { lang, busy: this.state.busy, live: (card) => this.live(card), solid: (card) => this.solid(card),
                 ticket: (this.state.case && this.state.case.ticket) || "" };
    }

    /** One solid "Raise a ticket" at a time: the newest, and none at all once the
     *  record has a ticket. */
    solid(card) {
        return this.live(card) && card.id === this.lastOffer && !this.state.case.ticket;
    }

    // -------------------------------------------------------------- the switch
    async start() {
        let got = null;
        try {
            got = await this.deps.call("rpc_status", []);
        } catch {
            return;                 // not for this person: nothing is added
        }
        if (!got || !got.enabled) {
            return;
        }
        this._meter(got);
        this.state.subjects = Array.isArray(got.subjects) ? got.subjects : [];
        this.state.enabled = true;
        this.state.on = this.deps.store.get("on") === "1";
    }

    _meter(got) {
        if (got && got.limit !== undefined) {
            this.state.used = count(got.used);
            this.state.limit = count(got.limit);
        }
    }

    /** `here`: what can be asked about on this screen — "row", "form" or "" —
     *  asked after the buttons are drawn. */
    switchTo(on, here = () => "row") {
        this.state.on = Boolean(on) && this.state.enabled;
        this.deps.store.set("on", this.state.on ? "1" : "0");
        this.state.hint = "";
        if (!this.state.on) {
            this.end();
        } else {
            const place = here();
            if (place !== "row") {
                this.state.hint = place ? "hintForm" : "hintNone";
            } else if (this.deps.store.get("told") !== "1") {
                this.state.hint = "hintRow";
                this.deps.store.set("told", "1");
            }
        }
        this.bump();
    }

    asks(model) {
        return this.state.enabled && this.state.subjects.includes(model);
    }

    // ---------------------------------------------------------------- the case
    /** A record was pointed at. The pictures are taken before anything opens. */
    async look(model, resId, el) {
        if (!this.state.on || !this.asks(model) || !resId) {
            return null;
        }
        this.press += 1;
        const press = this.press;
        this.end();
        this.state.hint = "";
        this.state.looking = `${model}:${resId}`;
        this.used = { model, resId };
        const path = this.deps.path();
        const [pictures, got, ticket] = await Promise.all([
            this.deps.take(el),
            this.deps.call("rpc_look", [model, resId]).catch(() => null),
            this._ticketOf(model, resId),
        ]);
        if (press !== this.press) {
            return null;            // another row was pressed since
        }
        this.state.looking = "";
        if (!this.state.on) {
            return null;
        }
        const card = this._card({ type: "look", model, resId, state: "error", title: "", factsLine: "",
                                  questions: [], text: "", picture: "" });
        if (got && got.ok && got.case_id) {
            const subject = got.subject || {};
            this._meter(got);
            Object.assign(card, {
                state: "ok", caseId: got.case_id, title: text(subject.title), factsLine: text(subject.facts_line),
                questions: (Array.isArray(got.questions) ? got.questions : []).map(text).filter(Boolean).slice(0, 3),
            });
            this.pictures = pictures;
            this.path = path;
            const row = pictures.find((p) => p.key === "picRecord");
            card.picture = row ? this.deps.links.make(row.blob) : "";
            this.shown = card;
            this.state.case = { id: got.case_id, model, resId, title: card.title, ticket };
        } else if (got && REFUSED.includes(got.state)) {
            card.state = got.state;
            card.text = text(got.text);
        } else {
            card.el = el;           // for "Try again" only: a kept row is a kept screen
        }
        this.bump();
        if (this.view) {
            this.view.show(card);
        }
        return card;
    }

    end() {
        if (this.shown) {
            if (this.shown.picture) {
                this.deps.links.drop(this.shown.picture);
                this.shown.picture = "";
            }
            this.shown = null;
        }
        for (const card of this.cards.values()) {
            card.el = null;
        }
        this.pictures = [];
        this.refused = [];
        this.lastOffer = 0;
        this.state.busy = false;
        if (this.state.case) {
            this.state.case = null;
            this.bump();
        }
    }

    // --------------------------------------------------------------- a question
    newAsk(question) {
        const card = this._card({
            type: "ask", caseId: this.state.case.id, question: String(question).trim(), stage: "reading",
            ticked: 0, answer: null, open: false, said: "", offer: false, later: false, ticket: "",
        });
        if (this.shown) {
            this.shown.questions = this.shown.questions.filter((q) => q !== card.question);
        }
        return card;
    }

    /** Ask, tick the checks, answer. Returns what the card came to: a state of
     *  the contract, "error", or "stopped" when the case ended meanwhile.
     *  `changed`: the card grew (the chat keeps its foot in view). */
    async runAsk(card, changed = () => {}) {
        const draw = () => {
            this.bump();
            changed();
        };
        this.state.busy = true;
        card.stage = "reading";
        card.last = "";
        draw();
        let answer = null;
        try {
            const got = await this.deps.call("rpc_ask", [card.caseId, card.question]);
            this._meter(got);
            answer = readAnswer(got);
        } catch {
            answer = null;
        }
        if (!this.live(card)) {
            card.stage = "stopped";
            draw();
            return "stopped";
        }
        if (!answer) {
            card.stage = "error";
            this.state.busy = false;
            draw();
            return "error";
        }
        card.answer = answer;
        if (answer.state === "other") {
            card.stage = "other";
            this.state.busy = false;
            draw();
            return "other";
        }
        const checks = answer.checks.length;
        if (checks && !this.deps.still()) {
            card.stage = "ticking";
            for (let n = 1; n <= checks; n++) {
                card.ticked = n;
                card.last = "check";
                draw();
                await this.deps.wait(Math.min(260, TICK_MS / checks));
            }
        }
        card.ticked = checks;
        card.stage = "done";
        card.last = "answer";
        if (["setup", "unsure"].includes(answer.state)) {
            this.lastOffer = card.id;
        }
        if (this.live(card)) {
            this.state.busy = false;
            if (REFUSED.includes(answer.state)) {
                this.end();
            }
        }
        draw();
        return answer.state;
    }

    /** The normal PayAI answer is on screen: one quiet line under it. */
    newStuck(caseId) {
        const card = this._card({ type: "stuck", caseId, ticket: "" });
        this.lastOffer = card.id;
        return card;
    }

    /** D10: PayAI's answer is not shown. The person gets the way to the support
     *  team instead. `why`: "setup", or "unsure" when nobody can tell. */
    refuse(question, why) {
        const caseId = this.state.case.id;
        const card = this._card({ type: "refused", caseId, why, later: false, ticket: "" });
        card.last = "answer";
        this.lastOffer = card.id;
        this.refused.push({ question: text(question).trim(), why });
        this._step(caseId, "unsolved");
        this.bump();
        return card;
    }

    // ------------------------------------------------------- what they said next
    async _step(caseId, kind, words = "") {
        try {
            await this.deps.call("rpc_step", [caseId, kind, words]);
        } catch {
            // Bookkeeping: the person's own way on never waits for it.
        }
    }

    helped(card, yes) {
        if (!this.live(card) || card.said) {
            return;
        }
        card.said = yes ? "yes" : "no";
        card.offer = !yes;
        card.last = "said";
        if (!yes) {
            this.lastOffer = card.id;
        }
        const step = this._step(card.caseId, yes ? "solved" : "unsolved");
        if (yes) {
            this.end();
        }
        this.bump();
        return step;
    }

    notNow(card) {
        card.later = true;
        card.last = "";
        this.bump();
    }

    toggleFacts(card) {
        card.open = !card.open;
        card.last = "facts";
        this.bump();
    }

    // --------------------------------------------------------------- the ticket
    async openTicket(card) {
        if (!this.live(card) || card.ticket === "opening") {
            return;
        }
        const caseId = card.caseId;
        const turn = (value) => {
            card.ticket = value;
            card.last = "ticket";
            this.bump();
        };
        const failed = () => this.live(card) && turn("failed");
        turn("opening");
        try {
            const [rights, got] = await Promise.all([
                this.deps.rights(), this.deps.call("rpc_case", [caseId])]);
            if (!this.live(card)) {
                return;
            }
            if (!rights.raiseTicket) {
                turn("denied");
                return;
            }
            this.company = rights.company;
            const opened = this.deps.openForm({
                company: rights.company, path: this.path, caseId, prefill: this._prefill(caseId, got),
                onUnavailable: failed,
                onCreated: (saved) => this._ticketMade(caseId, saved),
            });
            turn(opened ? "" : "failed");
        } catch {
            failed();
        }
    }

    /** Only what the person has already read on screen. */
    _prefill(caseId, got) {
        const seen = got && got.ok ? got : {};
        const lines = Array.isArray(seen.lines) ? seen.lines : [];
        const talk = [];
        const said = [];
        const add = (question, answer) => {
            talk.push({ who: "user", text: question }, { who: "payai", text: answer });
            if (answer) {
                said.push(answer);
            }
        };
        // What PayAI could not answer is not in the server's lines: the sentence
        // the person saw is put back in its place.
        const refused = this.refused.slice();
        for (const got of lines) {
            const asked = line(got.question);
            const at = got.state === "other" && asked ? refused.findIndex((r) => line(r.question).startsWith(asked)) : -1;
            add(text(got.question), at < 0 ? text(got.headline) : this.deps.words(refused.splice(at, 1)[0].why));
        }
        refused.forEach((r) => add(r.question, this.deps.words(r.why)));
        return {
            text: text(seen.question) || this._lastQuestion(caseId) || (this.refused[0] || {}).question || "",
            payai: {
                case_id: caseId,
                record: text((seen.subject || {}).title),
                found: said.length ? said[said.length - 1] : "",
                tried: [],
                conversation: talk.filter((line) => line.text),
            },
            pictures: this.pictures.map((p) => ({
                blob: p.blob, label: this.deps.words(p.key), note: (this.path || []).join(" › ") })),
        };
    }

    _lastQuestion(caseId) {
        const asked = [...this.cards.values()].filter((c) => c.type === "ask" && c.caseId === caseId);
        return asked.length ? asked[asked.length - 1].question : "";
    }

    _ticketMade(caseId, { reference, reply }) {
        const number = ticketNo(reference);
        const step = this._step(caseId, "ticket", number);
        if (this.state.case && this.state.case.id === caseId) {
            this._keepTicket(this.state.case);
            this.end();
        }
        const card = this._card({ type: "ticket", caseId, reference: number, reply });
        this.bump();
        if (this.view) {
            this.view.show(card);
        }
        return step;
    }

    // ------------------------------------------------ the ticket of a record
    /** [["model:id", case id]], oldest first. */
    _tickets() {
        try {
            const kept = JSON.parse(this.deps.store.get("tickets") || "[]");
            return Array.isArray(kept) ? kept.filter((row) => Array.isArray(row) && Number(row[1]) > 0) : [];
        } catch {
            return [];
        }
    }

    _keepTicket({ id, model, resId }) {
        const key = `${model}:${resId}`;
        const kept = this._tickets().filter((row) => row[0] !== key);
        kept.push([key, id]);
        this.deps.store.set("tickets", JSON.stringify(kept.slice(-MOST_TICKETS)));
    }

    /** The number of the ticket this person raised for this record, or "". */
    async _ticketOf(model, resId) {
        const row = this._tickets().find((kept) => kept[0] === `${model}:${resId}`);
        if (!row) {
            return "";
        }
        const got = await this.deps.call("rpc_case", [Number(row[1])]).catch(() => null);
        const about = (got && got.ok && got.subject) || {};
        return about.model === model && Number(about.id) === Number(resId) ? ticketNo(got.ticket_ref) : "";
    }
}
