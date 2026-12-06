/** @odoo-module **/
/* =============================================================================
   LEARNREV P2 — the (i) beside a column, and the card it opens.
   PLAINWORDS P1 — field help AT THE LABEL: point at a label and the card
   answers "what is this?" with an example; a one-line example under a box
   while it is typed in; a pin that keeps the help open (docked at the side
   on a wide screen) and follows the person field by field; "Show all help".

   NO PRODUCT TEMPLATE IMPORTS THIS (ledger W1). The (i) is laid at run time:
   for every field card whose manifest names an `anchor`, find the anchor
   element (`[data-coach="…"]`), then the first header inside it whose words
   are the card's column (or, for a heading written just above its anchor,
   the heading right before it), append one small button and mark the header
   `.lrn-fhl` (dotted underline, `cursor: help`). Idempotent, and re-run after
   the screen redraws — OWL replaces a table's header when its rows reload.

   THE CARD is one element on `document.body`. It opens on:
     hover    the pointer rests on a marked header for HOVER.open ms (HOVER.
              switch when a card is already open); it stays while the pointer
              is over the header, the card, or travelling between them
              (HOVER.grace), and closes when it leaves both — unless pinned.
              One delegated mouseover / mouseout pair on `document`, capture;
              nothing on a touch-only screen. Hover never moves focus.
     click    on the (i), Enter / Space on it, a tap: as before (toggle). A
              click on the header's OWN words still reaches the header — a
              sortable column keeps sorting (ledger W2); only the (i)'s press
              is swallowed.
   Escape closes it FIRST and swallows the key from every sibling listener
   (`stopImmediatePropagation`, test_assets test_06b); a glossary card and a
   field card never show together; a walkthrough spotlight, a lesson in front
   or the glossary card showing means hover does not open (no pile-ups).

   Keyboard: the (i) is a real <button>; focus returns to it on Escape. The
   card's tabs move with the arrow keys.
   ========================================================================== */
import { T, ic, SP, reduced } from "../engine/runtime";
import { closeGlossary, glossaryOpen } from "../engine/glossary";
import { fieldCardHTML, egLineHTML, fmt } from "./guide_panel";

/** Where a column's words can sit, in the cockpits the manifests cover. */
export const HEADER_SEL = "th, label, .pbd-fig-l, .pbim-gl-l, .pbr-lbl, .pbd-close-lab, .psr-bk-h, h2, h3, h4, span";
/** The card's widest size, and its margin from the viewport's edges. */
export const CARD_W = 372;
export const EDGE = 12;
/** Docking the pinned help needs this much width (the PayAI dock's rule). */
export const DOCK_MIN = 1280;
/** The docked help panel's width. */
export const DOCK_W = 360;
/** Hover intent, in ms: rest to open, rest to switch, travel grace. */
export const HOVER = { open: 320, switch: 80, grace: 320 };
const DEBOUNCE_MS = 120;
const TOAST_MS = 2600;

const QUOTE = String.fromCharCode(34);
const ENT = { "&amp;": "&", "&lt;": "<", "&gt;": ">", "&quot;": QUOTE, "&#39;": "'",
              "&#x27;": "'", "&nbsp;": " " };

/** What a person reads: tags out (each one a space), entities resolved,
 *  curly apostrophes straight, whitespace collapsed — the truth gate's own
 *  `norm()` (tests/guide_truth.py). */
export function norm(s) {
    return String(s === null || s === undefined ? "" : s)
        .replace(/<[^>]+>/g, " ")
        .replace(/&(amp|lt|gt|quot|#39|#x27|nbsp);/g, (m) => ENT[m] || m)
        .replace(/’/g, "'")
        .replace(/\s+/g, " ")
        .trim();
}

/* A label that wraps its own control ("Value type<select>…</select>") reads
   as its own words: a select's options, a button (an (i) already laid, a
   Change link) and a text box are not the header's text. */
const CONTROL_RE = /<(select|button|textarea)\b[\s\S]*?<\/\1>/gi;

/** A header's words, ignoring any (i) already inside it. */
export function headerText(el) {
    return norm(String((el && el.innerHTML) || "").replace(CONTROL_RE, " "));
}

/** The first header under `root` that reads exactly `column` (any of the
 *  given spellings — the English and the Vietnamese), or null. PLAINWORDS
 *  P1: when nothing inside matches, a heading written directly ABOVE the
 *  anchor (its previous sibling, e.g. "What should these values do?" over
 *  its choices) counts too. */
export function findHeader(root, column) {
    const wants = (Array.isArray(column) ? column : [column])
        .map((c) => norm(c).toLowerCase()).filter(Boolean);
    if (!root || !wants.length || !root.querySelectorAll) {
        return null;
    }
    for (const el of Array.from(root.querySelectorAll(HEADER_SEL))) {
        if (el.closest && el.closest(".lrn-coachhost, .lrn-fieldcard")) {
            continue;
        }
        if (wants.includes(headerText(el).toLowerCase())) {
            return el;
        }
    }
    const above = root.previousElementSibling;
    if (above && above.matches && above.matches("h2, h3, h4, label")
            && wants.includes(headerText(above).toLowerCase())) {
        return above;
    }
    return null;
}

function spellings(card) {
    const out = [card.column];
    for (const c of card.columns || []) {
        if (c && !out.includes(c)) {
            out.push(c);
        }
    }
    return out;
}

// ------------------------------------------------------------ the control
/** What a header can label. A radiogroup / combobox / a button that opens a
 *  picker is a control too (the line shows under it), but only a real box
 *  can be filled (`canFill`). */
export const CONTROL_SEL = "input:not([type=hidden]):not([type=checkbox]):not([type=radio]):not([type=file]), "
    + "select, textarea, [role=radiogroup], [role=combobox], button[aria-haspopup]";

/**
 * The control a header labels, or null: `<label for>`'s target; a control
 * inside the header (a label that wraps its box); else the element right
 * after the header, when it is a control. Pure over the DOM; no side effect.
 */
export function controlFor(header) {
    if (!header) {
        return null;
    }
    const forId = header.getAttribute && header.getAttribute("for");
    if (forId) {
        const doc = header.ownerDocument || (typeof document !== "undefined" ? document : null);
        const target = doc && doc.getElementById ? doc.getElementById(forId) : null;
        if (target) {
            return target;
        }
    }
    const inner = header.querySelector ? header.querySelector(CONTROL_SEL) : null;
    if (inner) {
        return inner;
    }
    let next = header.nextElementSibling || null;
    while (next && next.classList && next.classList.contains("lrn-egline")) {
        next = next.nextElementSibling || null;
    }
    return next && next.matches && next.matches(CONTROL_SEL) ? next : null;
}

/* The value a box held when the help first saw it: "default" means the
   person has not changed it since the screen drew it. */
const firstSeen = new WeakMap();

/** Remember a control's value the first time the help sees it. */
export function noteDefault(control) {
    if (control && typeof control === "object" && !firstSeen.has(control) && "value" in control) {
        firstSeen.set(control, String(control.value || ""));
    }
}

/**
 * "Use the example" is offered only when the field has a `fill`, its control
 * is a real box (input / textarea / select — never a custom widget), it can
 * be edited, and it is empty or still holds what the screen first drew.
 */
export function canFill(card, control) {
    if (!card || !card.fill || !control) {
        return false;
    }
    const tag = String(control.tagName || "").toUpperCase();
    if (!["INPUT", "TEXTAREA", "SELECT"].includes(tag)) {
        return false;
    }
    if (control.disabled || control.readOnly) {
        return false;
    }
    if (tag === "SELECT") {
        const opts = Array.from(control.options || []);
        if (!opts.some((o) => o.value === card.fill)) {
            return false;
        }
    }
    const v = String(control.value || "");
    return !v || (firstSeen.has(control) && firstSeen.get(control) === v);
}

/** Set a box the way a person would: its own value setter, then `input`
 *  and `change`, so the screen's own code reacts. True when it took. */
export function fillControl(control, value) {
    if (!control) {
        return false;
    }
    let setter = null;
    try {
        const proto = Object.getPrototypeOf(control);
        const desc = proto && Object.getOwnPropertyDescriptor(proto, "value");
        setter = desc && desc.set;
    } catch {
        setter = null;
    }
    if (setter) {
        setter.call(control, value);
    } else {
        control.value = value;
    }
    const make = (type) => (typeof Event === "function"
        ? new Event(type, { bubbles: true }) : { type, bubbles: true });
    control.dispatchEvent(make("input"));
    control.dispatchEvent(make("change"));
    return String(control.value) === String(value);
}

// -------------------------------------------------------------- placement
/**
 * Where the floating card goes. Pure. `anchor` is the header's rect (with
 * its (i)); `control` the labelled box's rect (with the line under it), or
 * null; `card` {h}; `view` {w, h}; `dock` the width PayAI's dock takes on
 * the right. Below the CONTROL when the header labels one (the box being
 * typed in stays visible), else below → above → beside the header. Never
 * wider than the viewport minus 24 px, never under docked PayAI.
 */
export function placeCard({ anchor, control = null, card = {}, view, dock = 0 }) {
    const right = view.w - dock - EDGE;
    const w = Math.max(160, Math.min(CARD_W, right - EDGE, view.w - 2 * EDGE));
    const h = card.h || 320;
    const vh = view.h;
    const clampLeft = (x) => Math.max(EDGE, Math.min(x, right - w));
    let left = clampLeft(anchor.left);
    let top;
    let side = "below";
    const below = control || anchor;
    // Beside: clear the label AND its box, so the box stays in view.
    const by = control ? {
        left: Math.min(anchor.left, control.left), right: Math.max(anchor.right, control.right),
        top: Math.min(anchor.top, control.top), bottom: Math.max(anchor.bottom, control.bottom),
    } : anchor;
    by.height = by.bottom - by.top;
    if (vh - below.bottom > h + 16) {
        top = below.bottom + 8;
    } else if (anchor.top > h + 16) {
        top = anchor.top - h - 8;
        side = "above";
    } else if (by.right + 12 + w < right) {
        left = by.right + 12;
        top = by.top + by.height / 2 - h / 2;
        side = "beside";
    } else if (by.left - 12 - w > EDGE) {
        left = by.left - 12 - w;
        top = by.top + by.height / 2 - h / 2;
        side = "beside";
    } else {
        top = below.bottom + 8;
    }
    top = Math.max(8, Math.min(top, vh - Math.min(h, vh - 16) - 8));
    return { left: Math.round(left), top: Math.round(top), width: Math.round(w), side };
}

/**
 * Dock or float (S6). Pure. A PINNED card docks as a side panel only on a
 * wide screen while PayAI is not docked there (one side panel at a time:
 * PayAI wins, D2); everything else floats.
 */
export function helpDockMode({ width, payaiDocked, pinned }) {
    return pinned && Number(width) >= DOCK_MIN && !payaiDocked ? "dock" : "float";
}

// ------------------------------------------------------------- hover intent
const closestOf = (el, sel) => (el && el.closest ? el.closest(sel) : null);
const HL_SEL = ".lrn-fhl[data-lrn-fhl]";

/**
 * The pointer's intent, with injected timers (the test uses fake ones).
 * deps: open(key, header) · close() · state() → {open, key, via, pinned} ·
 * blocked() · canHover() · setTimeout / clearTimeout.
 */
export class HoverIntent {
    constructor(deps) {
        this.d = deps;
        this.openT = null;
        this.closeT = null;
        this.pending = "";
    }

    _set(fn, ms) {
        return (this.d.setTimeout || setTimeout)(fn, ms);
    }

    _clear(t) {
        if (t) {
            (this.d.clearTimeout || clearTimeout)(t);
        }
    }

    cancelOpen() {
        this._clear(this.openT);
        this.openT = null;
        this.pending = "";
    }

    cancelClose() {
        this._clear(this.closeT);
        this.closeT = null;
    }

    cancel() {
        this.cancelOpen();
        this.cancelClose();
    }

    over(target) {
        if (!this.d.canHover()) {
            return;
        }
        if (closestOf(target, ".lrn-fieldcard")) {
            this.cancelClose();
            return;
        }
        const h = closestOf(target, HL_SEL);
        if (!h) {
            return;
        }
        const key = h.getAttribute("data-lrn-fhl");
        const st = this.d.state();
        if (st.open && st.key === key) {
            this.cancelClose();
            this.cancelOpen();
            return;
        }
        if (this.pending === key || this.d.blocked()) {
            return;
        }
        this.cancelOpen();
        this.pending = key;
        this.openT = this._set(() => {
            this.openT = null;
            this.pending = "";
            if (!this.d.blocked()) {
                this.cancelClose();
                this.d.open(key, h);
            }
        }, st.open ? HOVER.switch : HOVER.open);
    }

    out(target, related) {
        if (!this.d.canHover()) {
            return;
        }
        const h = closestOf(target, HL_SEL);
        const card = closestOf(target, ".lrn-fieldcard");
        if (!h && !card) {
            return;
        }
        if (related && ((h && h.contains(related)) || (card && card.contains(related)))) {
            return;
        }
        if (h && this.pending === h.getAttribute("data-lrn-fhl")) {
            this.cancelOpen();
        }
        const st = this.d.state();
        if (!st.open || st.pinned || st.via !== "hover") {
            return;
        }
        // Into the card, or back onto the open card's own header: stay.
        const into = closestOf(related, HL_SEL);
        if (closestOf(related, ".lrn-fieldcard") || (into && into.getAttribute("data-lrn-fhl") === st.key)) {
            return;
        }
        this.cancelClose();
        this.closeT = this._set(() => {
            this.closeT = null;
            const now = this.d.state();
            if (now.open && !now.pinned && now.via === "hover") {
                this.d.close();
            }
        }, HOVER.grace);
    }
}

// ---------------------------------------------------------------- the (i)
/**
 * Lay one (i) per field card that has an anchor and a visible header, and
 * mark the header `.lrn-fhl` (PLAINWORDS P1). Returns {added, present,
 * missing: [keys with no header on screen]}. `onOpen(key, button)` runs on a
 * press; the press never reaches the header (a sortable column must not sort).
 */
export function injectInfo(doc, fields, onOpen) {
    const out = { added: 0, present: 0, missing: [] };
    for (const card of fields || []) {
        if (!card || !card.anchor || !card.key) {
            continue;
        }
        let header = null;
        for (const anchor of Array.from(doc.querySelectorAll(`[data-coach="${card.anchor}"]`))) {
            header = findHeader(anchor, spellings(card));
            if (header) {
                break;
            }
        }
        if (!header) {
            out.missing.push(card.key);
            continue;
        }
        markHeader(header, card.key);
        if (header.querySelector(`.lrn-i[data-learn-field="${card.key}"]`)) {
            out.present += 1;
            continue;
        }
        // A label inside a clickable tile (a KPI button) cannot hold a second
        // <button>: there the (i) is a span with the button role, reachable
        // by Tab and pressed with Enter or Space.
        const nested = !!(header.closest && header.closest("button, a, [role='button']"));
        const btn = doc.createElement(nested ? "span" : "button");
        if (nested) {
            btn.setAttribute("role", "button");
            btn.setAttribute("tabindex", "0");
            btn.addEventListener("keydown", (ev) => {
                if (ev.key === "Enter" || ev.key === " ") {
                    ev.preventDefault();
                    ev.stopPropagation();
                    onOpen(card.key, btn);
                }
            });
        } else {
            btn.type = "button";
        }
        btn.className = "lrn-i";
        btn.setAttribute("data-learn-field", card.key);
        const label = `${T("explainField")}${SP}${card.column}`;
        btn.setAttribute("aria-label", label);
        btn.setAttribute("title", label);
        btn.innerHTML = ic("info");
        const press = (ev) => {
            ev.preventDefault();
            ev.stopPropagation();
            onOpen(card.key, btn);
        };
        btn.addEventListener("click", press);
        // A sortable header listens for the press on its own element; the
        // button keeps the whole gesture to itself.
        btn.addEventListener("pointerdown", (ev) => ev.stopPropagation());
        header.appendChild(btn);
        out.added += 1;
        // The box's value as the screen drew it ("Use the example" offers
        // itself only while it is untouched).
        noteDefault(controlFor(header));
    }
    return out;
}

function markHeader(header, key) {
    if (header.classList) {
        header.classList.add("lrn-fhl");
    }
    if (header.setAttribute) {
        header.setAttribute("data-lrn-fhl", key);
    }
}

/** Take every (i) off the page (the switch went off, or another screen). */
export function removeInfo(doc, keep) {
    for (const el of Array.from(doc.querySelectorAll(".lrn-i[data-learn-field]"))) {
        if (!keep || !keep.includes(el.getAttribute("data-learn-field"))) {
            el.remove();
        }
    }
    for (const el of Array.from(doc.querySelectorAll(HL_SEL))) {
        if (!keep || !keep.includes(el.getAttribute("data-lrn-fhl"))) {
            el.classList.remove("lrn-fhl", "lrn-fhl-on", "lrn-fhl-pulse");
            el.removeAttribute("data-lrn-fhl");
        }
    }
}

/** The marked header of a field on this page, or null. */
export function helpHeader(key, doc) {
    const d = doc || document;
    return key && d.querySelector ? d.querySelector(`.lrn-fhl[data-lrn-fhl="${key}"]`) : null;
}

/** Is there any field help on this page? (`?` and the menu item ask.) */
export function hasHelpOnPage(doc) {
    const d = doc || document;
    return !!(d.querySelector && d.querySelector(HL_SEL));
}

/** The active layer: the one whose fields the hover, the pin and the line
 *  read (there is one drawer, so one layer). */
let layer = null;

/**
 * Keeps the (i) on screen while OWL redraws: one MutationObserver on the
 * action manager, debounced, that re-runs the (idempotent) injection.
 * PLAINWORDS P1: also owns the delegated hover / focus listeners while it
 * runs. `opts.blocked()`: a walkthrough, a lesson in front — hover waits.
 */
export class InfoLayer {
    constructor(doc, getFields, onOpen, opts = {}) {
        this.doc = doc;
        this.getFields = getFields;
        this.onOpen = onOpen;
        this.opts = opts;
        this.timer = null;
        this.observer = null;
        this.last = { added: 0, present: 0, missing: [] };
    }

    run() {
        const fields = this.getFields() || [];
        removeInfo(this.doc, fields.map((f) => f.key));
        this.last = injectInfo(this.doc, fields, this.onOpen);
        return this.last;
    }

    /** A field's card data, or null. */
    card(key) {
        return (this.getFields() || []).find((f) => f.key === key) || null;
    }

    /** The screen's fields whose header is on the page, in manifest order. */
    onPage() {
        return (this.getFields() || []).filter((f) => helpHeader(f.key, this.doc));
    }

    /** Open `key`'s card the way its (i) would (`via`: hover, focus, line). */
    openKey(key, via) {
        const header = helpHeader(key, this.doc);
        const btn = header && header.querySelector(`.lrn-i[data-learn-field="${key}"]`);
        if (btn) {
            this.onOpen(key, btn, { via });
        }
    }

    blocked() {
        return !!(this.opts.blocked && this.opts.blocked());
    }

    start() {
        layer = this;
        install();
        this.run();
        if (this.observer || typeof MutationObserver === "undefined") {
            return;
        }
        const root = this.doc.querySelector(".o_action_manager") || this.doc.body;
        if (!root) {
            return;
        }
        this.observer = new MutationObserver(() => {
            clearTimeout(this.timer);
            this.timer = setTimeout(() => this.run(), DEBOUNCE_MS);
        });
        this.observer.observe(root, { childList: true, subtree: true });
    }

    stop() {
        clearTimeout(this.timer);
        if (this.observer) {
            this.observer.disconnect();
            this.observer = null;
        }
        removeInfo(this.doc);
        if (layer === this) {
            layer = null;
            hover.cancel();
            removeLine();
            closeFieldCard(false);
            setHelpAll(false);
        }
    }
}

// ---------------------------------------------------------------- the card
let cardEl = null;
let cardBtn = null;
let cardKey = "";
let cardVia = "";
let cardData = null;
let cardOpts = {};
let pinned = false;
let installed = false;
let handler = null;
let hlEl = null;

function ensureCard() {
    if (cardEl && cardEl.isConnected) {
        return cardEl;
    }
    cardEl = document.createElement("div");
    cardEl.className = "lrn-fieldcard";
    cardEl.setAttribute("role", "dialog");
    cardEl.hidden = true;
    document.body.appendChild(cardEl);
    return cardEl;
}

/** Whether a field card is showing (the drawer's Escape ladder asks). */
export function fieldCardOpen() {
    return !!(cardEl && !cardEl.hidden);
}

/** The card's state, as the hover intent reads it. */
export function cardState() {
    return { open: fieldCardOpen(), key: cardKey, via: cardVia, pinned };
}

/** Is the card kept open (pinned)? */
export function cardPinned() {
    return pinned && fieldCardOpen();
}

function setHighlight(header) {
    if (hlEl && hlEl !== header && hlEl.classList) {
        hlEl.classList.remove("lrn-fhl-on");
    }
    hlEl = header || null;
    if (hlEl && hlEl.classList) {
        hlEl.classList.add("lrn-fhl-on");
    }
}

/** Close the card; true when one was open. Focus goes back to its (i).
 *  Closing always releases the pin (a pin lives only while its card does). */
export function closeFieldCard(refocus) {
    if (!fieldCardOpen()) {
        pinned = false;
        return false;
    }
    cardEl.hidden = true;
    cardEl.classList.remove("in", "lrn-fc-docked");
    document.body.classList.remove("lrn-help-docked");
    pinned = false;
    setHighlight(null);
    const btn = cardBtn;
    const from = cardVia;
    cardBtn = null;
    cardKey = "";
    cardVia = "";
    cardData = null;
    if (refocus && btn && btn.isConnected) {
        btn.focus();
    }
    if (from === "line") {
        maybeDropLine();
    }
    return true;
}

/** The width PayAI's dock takes on the right, or 0. */
function dockWidth() {
    if (!payaiDocked()) {
        return 0;
    }
    const el = document.querySelector(".lrn-drawer");
    return el ? el.getBoundingClientRect().width : 420;
}

function payaiDocked() {
    return document.body.classList.contains("lrn-docked") && window.innerWidth >= DOCK_MIN;
}

function rectOf(el) {
    const r = el.getBoundingClientRect();
    return { left: r.left, top: r.top, right: r.right, bottom: r.bottom, width: r.width, height: r.height };
}

function unionRect(a, b) {
    if (!b) {
        return a;
    }
    const left = Math.min(a.left, b.left);
    const top = Math.min(a.top, b.top);
    const right = Math.max(a.right, b.right);
    const bottom = Math.max(a.bottom, b.bottom);
    return { left, top, right, bottom, width: right - left, height: bottom - top };
}

/** Place the floating card by the header of the open field. */
function place() {
    if (!fieldCardOpen() || cardEl.classList.contains("lrn-fc-docked")) {
        return;
    }
    const header = helpHeader(cardKey) || (cardBtn && cardBtn.isConnected ? cardBtn : null);
    if (!header) {
        return;
    }
    const control = controlFor(header);
    const line = control && lineEl && lineEl.isConnected && lineEl.dataset.key === cardKey ? lineEl : null;
    const view = { w: window.innerWidth, h: window.innerHeight };
    // Width first: the height depends on it.
    const at0 = placeCard({ anchor: rectOf(header), control: null, card: { h: 0 }, view, dock: dockWidth() });
    cardEl.style.width = `${at0.width}px`;
    const at = placeCard({
        anchor: rectOf(header),
        control: control ? unionRect(rectOf(control), line ? rectOf(line) : null) : null,
        card: { h: cardEl.offsetHeight || 320 },
        view,
        dock: dockWidth(),
    });
    cardEl.style.left = `${at.left}px`;
    cardEl.style.top = `${at.top}px`;
    cardEl.classList.toggle("above", at.side === "above");
}

/** The docked panel's Previous / Next: the screen's fields on the page. */
function navFor(key) {
    if (!layer) {
        return null;
    }
    const keys = layer.onPage().map((f) => f.key);
    const i = keys.indexOf(key);
    if (i < 0) {
        return null;
    }
    return { prev: i > 0 ? keys[i - 1] : "", next: i < keys.length - 1 ? keys[i + 1] : "" };
}

/** Draw the open card (in place — a swap keeps the element, no flicker). */
function draw() {
    const el = cardEl;
    const mode = helpDockMode({ width: window.innerWidth, payaiDocked: payaiDocked(), pinned });
    const header = helpHeader(cardKey) || null;
    const control = header ? controlFor(header) : null;
    const nav = mode === "dock" ? navFor(cardKey) : null;
    el.dataset.key = cardKey;
    el.setAttribute("aria-label", (cardData && cardData.column) || "");
    el.innerHTML = fieldCardHTML(cardData, {
        floating: true,
        pinned,
        watch: !!cardOpts.watch,
        show: !!header,
        canFill: canFill(cardData, control),
        nav: nav ? { prev: !!nav.prev, next: !!nav.next } : null,
        idp: "lrnfc",
    });
    el.classList.toggle("lrn-fc-docked", mode === "dock");
    el.classList.toggle("pinned", pinned);
    document.body.classList.toggle("lrn-help-docked", mode === "dock");
    if (mode === "dock") {
        const navbar = document.querySelector(".o_main_navbar");
        const top = navbar ? Math.max(0, Math.round(navbar.getBoundingClientRect().bottom)) : 0;
        document.documentElement.style.setProperty("--lrn-dock-top", `${top}px`);
        el.style.left = "";
        el.style.top = "";
        el.style.width = "";
    } else {
        place();
    }
    setHighlight(header);
}

/**
 * Open the card for `card` beside `btn`. `opts.watch`: a walkthrough step
 * points at this field's anchor. `opts.onAction(kind, key)` receives the
 * presses the drawer owns: "guide", "watch", "up", "down". `opts.via`:
 * click (default; toggles), hover, focus (a pinned card follows), line
 * ("What is this?" under a box).
 */
export function openFieldCard(btn, card, opts = {}) {
    install();
    closeGlossary();
    const el = ensureCard();
    const via = opts.via || "click";
    if (fieldCardOpen() && cardKey === card.key) {
        if (via === "click" || via === "line") {
            if (cardVia === "hover" || cardVia === "focus") {
                // A click on a card the pointer opened keeps it open.
                cardVia = via;
                return;
            }
            if (!pinned && cardBtn === btn) {
                closeFieldCard(true);
            }
        }
        return;
    }
    const swap = fieldCardOpen();
    handler = opts.onAction || null;
    cardKey = card.key;
    cardData = card;
    cardOpts = { watch: !!opts.watch };
    cardBtn = btn;
    // A pinned card keeps how it was opened (it is held open either way).
    cardVia = pinned && swap ? cardVia : via;
    el.hidden = false;
    draw();
    if (!swap) {
        el.classList.remove("in");
        if (!reduced()) {
            // Reflow, then the 160 ms fade-up (guide.scss lrn-fc-in).
            void el.offsetWidth;
        }
        el.classList.add("in");
    }
}

/** Re-decide dock or float (PayAI docked or undocked, the window resized). */
export function syncHelpDock() {
    if (fieldCardOpen()) {
        draw();
    }
}

/** Pin / unpin the open card (S6). */
export function togglePin() {
    if (!fieldCardOpen()) {
        return;
    }
    pinned = !pinned;
    if (pinned && cardVia === "hover") {
        cardVia = "click";
    }
    draw();
    const btn = cardEl.querySelector(".lrn-fc-pin");
    if (btn && btn.focus) {
        btn.focus();
    }
}

/** The card's "and N more": the rest of the chips, in place. Works in the
 *  floating card and in the Fields card alike. */
function expandMore(btn) {
    const box = btn.parentElement;
    for (const chip of Array.from(box.querySelectorAll(".lrn-fc-chip[hidden]"))) {
        chip.hidden = false;
    }
    btn.remove();
}

/** Show one tab of a card (floating or a Fields row): pure DOM toggle. */
export function selectTab(tab, focus) {
    const strip = tab && tab.parentElement;
    const root = strip && strip.parentElement;
    if (!root) {
        return;
    }
    const key = tab.getAttribute("data-fctab");
    for (const t of Array.from(strip.querySelectorAll("[data-fctab]"))) {
        const on = t === tab;
        t.classList.toggle("on", on);
        t.setAttribute("aria-selected", on ? "true" : "false");
        t.setAttribute("tabindex", on ? "0" : "-1");
    }
    for (const p of Array.from(root.querySelectorAll(":scope > [data-fcpane]"))) {
        p.hidden = p.getAttribute("data-fcpane") !== key;
    }
    if (focus && tab.focus) {
        tab.focus();
    }
}

/** Arrow keys on a tab strip: the next / previous / first / last tab. */
export function tabKey(tab, key) {
    const tabs = Array.from(((tab && tab.parentElement) || { querySelectorAll: () => [] })
        .querySelectorAll("[data-fctab]"));
    const i = tabs.indexOf(tab);
    if (i < 0) {
        return null;
    }
    const n = tabs.length;
    const to = { ArrowRight: (i + 1) % n, ArrowLeft: (i - 1 + n) % n, Home: 0, End: n - 1 }[key];
    if (to === undefined) {
        return null;
    }
    selectTab(tabs[to], true);
    return tabs[to];
}

/** "Show me" without a walkthrough: the field into view, one pulse. */
export function showField(key) {
    const header = helpHeader(key);
    if (!header) {
        return false;
    }
    const target = controlFor(header) || header;
    if (target.scrollIntoView) {
        target.scrollIntoView({ block: "nearest", behavior: reduced() ? "auto" : "smooth" });
    }
    header.classList.remove("lrn-fhl-pulse");
    void header.offsetWidth;
    header.classList.add("lrn-fhl-pulse");
    setTimeout(() => header.classList.remove("lrn-fhl-pulse"), 1700);
    return true;
}

/** Can "Use the example" act for this field on this page? */
export function canFillKey(card) {
    const header = card && helpHeader(card.key);
    return !!(header && canFill(card, controlFor(header)));
}

/** "Use the example": fill the field's box and say so. */
export function fillField(card) {
    const header = card && helpHeader(card.key);
    const control = header && controlFor(header);
    if (!canFill(card, control)) {
        return false;
    }
    const ok = fillControl(control, card.fill);
    if (ok) {
        toast(fmt(T("fhFilled"), { v: card.fill }));
        if (fieldCardOpen() && cardKey === card.key) {
            draw();
        }
    }
    return ok;
}

let toastEl = null;
let toastT = null;

/** A short note at the bottom of the screen (role=status). */
export function toast(text) {
    if (toastEl && toastEl.isConnected) {
        toastEl.remove();
    }
    clearTimeout(toastT);
    toastEl = document.createElement("div");
    toastEl.className = "lrn-fh-toast";
    toastEl.setAttribute("role", "status");
    toastEl.textContent = text;
    document.body.appendChild(toastEl);
    toastT = setTimeout(() => toastEl && toastEl.remove(), TOAST_MS);
}

// ------------------------------------------------------- the line (S5)
let lineEl = null;
let lineControl = null;
let lineHover = false;

/** The one example line on the page, or null. */
export function egLine() {
    return lineEl && lineEl.isConnected ? lineEl : null;
}

/** Put the one line under `control` for `card` (any other line goes). */
export function showLine(control, card) {
    const html = egLineHTML(card);
    if (!control || !html) {
        removeLine();
        return null;
    }
    if (egLine() && lineControl === control && lineEl.dataset.key === card.key) {
        return lineEl;
    }
    removeLine();
    const doc = control.ownerDocument || document;
    lineEl = doc.createElement("div");
    lineEl.className = "lrn-egline";
    lineEl.setAttribute("role", "note");
    lineEl.dataset.key = card.key;
    lineEl.innerHTML = html;
    control.insertAdjacentElement("afterend", lineEl);
    lineControl = control;
    lineHover = false;
    return lineEl;
}

/** Take the line away. */
export function removeLine() {
    if (lineEl && lineEl.isConnected) {
        lineEl.remove();
    }
    lineEl = null;
    lineControl = null;
    lineHover = false;
}

/** Drop the line unless it is still wanted: its box has focus, the pointer
 *  is on it, or the card was opened from it. */
function maybeDropLine() {
    if (!egLine()) {
        return;
    }
    const active = document.activeElement;
    const focused = lineControl && active && (lineControl === active || (lineControl.contains && lineControl.contains(active)));
    const fromLine = fieldCardOpen() && cardVia === "line" && cardKey === lineEl.dataset.key;
    if (!focused && !lineHover && !fromLine) {
        removeLine();
    }
}

/** The marked header whose control is (or holds) `el`, or null. */
export function headerForControl(el, doc) {
    if (!el) {
        return null;
    }
    const d = doc || document;
    for (const h of Array.from(d.querySelectorAll(HL_SEL))) {
        const c = controlFor(h);
        if (c && (c === el || (c.contains && c.contains(el)))) {
            return h;
        }
    }
    return null;
}

// ------------------------------------------------- show all help (S7)
/** Light every label that has help (`body.lrn-help-all`); returns the state. */
export function setHelpAll(on) {
    if (typeof document === "undefined" || !document.body) {
        return false;
    }
    document.body.classList.toggle("lrn-help-all", !!on);
    return !!on;
}

export function helpAllOn() {
    return !!(typeof document !== "undefined" && document.body
        && document.body.classList.contains("lrn-help-all"));
}

export function toggleHelpAll() {
    return setHelpAll(!helpAllOn());
}

// ---------------------------------------------------------- the listeners
function canHover() {
    try {
        return !window.matchMedia("(hover: none)").matches;
    } catch {
        return true;
    }
}

const hover = new HoverIntent({
    open: (key) => layer && layer.openKey(key, "hover"),
    close: () => closeFieldCard(false),
    state: () => cardState(),
    blocked: () => !layer || layer.blocked() || glossaryOpen(),
    canHover: () => canHover(),
});

/** The document click (capture). Exported for the test: a press on a
 *  header's own words is never touched (W2) — only the card's own buttons,
 *  "and N more", the tabs and the line's "What is this?" are handled. */
export function handleClick(ev) {
    const t = ev.target;
    const more = t.closest && t.closest("[data-fcmore]");
    if (more) {
        ev.preventDefault();
        expandMore(more);
        return;
    }
    const tab = t.closest && t.closest("[data-fctab]");
    if (tab) {
        ev.preventDefault();
        selectTab(tab, false);
        return;
    }
    const eg = t.closest && t.closest("[data-fceg]");
    if (eg) {
        ev.preventDefault();
        if (layer) {
            layer.openKey(eg.getAttribute("data-fceg"), "line");
        }
        return;
    }
    if (!fieldCardOpen()) {
        return;
    }
    const inCard = t.closest && t.closest(".lrn-fieldcard");
    if (inCard) {
        const act = t.closest("[data-fc]");
        if (!act) {
            return;
        }
        ev.preventDefault();
        const kind = act.getAttribute("data-fc");
        const key = cardKey;
        if (kind === "close") {
            closeFieldCard(true);
        } else if (kind === "pin") {
            togglePin();
        } else if (kind === "prev" || kind === "next") {
            const nav = navFor(key);
            const to = nav && nav[kind];
            if (to && layer) {
                layer.openKey(to, "focus");
                const h = helpHeader(to);
                if (h && h.scrollIntoView) {
                    h.scrollIntoView({ block: "nearest", behavior: reduced() ? "auto" : "smooth" });
                }
            }
        } else if (kind === "fill") {
            fillField(cardData);
        } else if (kind === "show") {
            showField(key);
        } else {
            if (handler) {
                handler(kind, key, act);
            }
            if (kind === "guide" || kind === "watch") {
                closeFieldCard(false);
            }
        }
        return;
    }
    if (pinned) {
        return;
    }
    if (!(t.closest && t.closest(".lrn-i, .lrn-egline"))) {
        closeFieldCard(false);
    }
}

/** The document keydown (capture): Escape closes the card first; the arrow
 *  keys move a card's tabs. */
export function handleKey(ev) {
    if (ev.key === "Escape" && closeFieldCard(true)) {
        // Every surface's Escape listener is on `document` at capture
        // too; only stopImmediatePropagation keeps one Escape to one rung.
        ev.stopImmediatePropagation();
        ev.preventDefault();
        return;
    }
    const tab = ev.target && ev.target.closest && ev.target.closest("[data-fctab]");
    if (tab && tabKey(tab, ev.key)) {
        ev.preventDefault();
    }
}

/* When the pointer last really moved. A label can slide under a pointer that
   is resting still (the line under a box pushes the form down); the browser
   then reports a mouseover nobody made. Hover counts only right after a real
   move (walk W4: focusing the scheme box opened the From card by itself). */
let lastMove = -Infinity;
export const MOVE_FRESH_MS = 250;

/* A mouseover with no recent move waits here: the browser sends mouseover
   BEFORE the mousemove of the same motion, so a real arrival is confirmed by
   the move that follows on that element; a label that slid under a still
   pointer never gets one. */
let heldOver = null;

export function handleMove(ev) {
    lastMove = Date.now();
    const held = heldOver;
    heldOver = null;
    if (held && ev && ev.target && (held === ev.target || (held.contains && held.contains(ev.target)))) {
        hover.over(held);
    }
}

export function handleOver(ev) {
    if (ev.target.closest && ev.target.closest(".lrn-gloss") && fieldCardOpen() && !pinned) {
        // A glossary card and a field card never show together.
        closeFieldCard(false);
        return;
    }
    if (lineEl && lineEl.contains && lineEl.contains(ev.target)) {
        lineHover = true;
    }
    if (Date.now() - lastMove > MOVE_FRESH_MS) {
        heldOver = ev.target;
        return;
    }
    hover.over(ev.target);
}

export function handleOut(ev) {
    if (heldOver && heldOver === ev.target) {
        heldOver = null;
    }
    if (lineEl && lineEl.contains && lineEl.contains(ev.target)
            && !(ev.relatedTarget && lineEl.contains(ev.relatedTarget))) {
        lineHover = false;
        maybeDropLine();
    }
    hover.out(ev.target, ev.relatedTarget);
}

/** Focus on a box whose label has help: the line under it; a pinned card
 *  follows to that field. */
export function handleFocusIn(ev) {
    const t = ev.target;
    if (t.closest && t.closest(".lrn-gloss") && fieldCardOpen() && !pinned) {
        closeFieldCard(false);
        return;
    }
    if (!layer || (t.closest && t.closest(".lrn-fieldcard, .lrn-egline, .lrn-coachhost"))) {
        return;
    }
    const header = headerForControl(t, layer.doc);
    if (!header) {
        if (egLine() && !(lineControl && lineControl.contains && lineControl.contains(t))) {
            maybeDropLine();
        }
        return;
    }
    const key = header.getAttribute("data-lrn-fhl");
    const card = layer.card(key);
    const control = controlFor(header);
    noteDefault(control);
    if (card && card.example_short) {
        showLine(control, card);
    } else {
        removeLine();
    }
    if (pinned && fieldCardOpen() && cardKey !== key) {
        layer.openKey(key, "focus");
    }
}

export function handleFocusOut() {
    // After the focus has landed (the related target is not always known).
    setTimeout(maybeDropLine, 0);
}

/** The document listeners, once (the drawer calls it while the Guide is on,
 *  so a Fields card's tabs switch even on a screen with no (i) laid). */
export function installFieldHelp() {
    install();
}

function install() {
    if (installed) {
        return;
    }
    installed = true;
    document.addEventListener("click", handleClick, true);
    document.addEventListener("keydown", handleKey, true);
    document.addEventListener("mousemove", handleMove, { capture: true, passive: true });
    document.addEventListener("mouseover", handleOver, true);
    document.addEventListener("mouseout", handleOut, true);
    document.addEventListener("focusin", handleFocusIn, true);
    document.addEventListener("focusout", handleFocusOut, true);
    window.addEventListener("scroll", (ev) => {
        if (!fieldCardOpen() || (ev.target && ev.target.closest && cardEl.contains(ev.target))) {
            return;
        }
        if (helpHeader(cardKey) || (cardBtn && cardBtn.isConnected)) {
            place();
        } else if (!pinned) {
            closeFieldCard(false);
        }
    }, true);
    window.addEventListener("resize", () => {
        if (pinned) {
            syncHelpDock();
        } else {
            closeFieldCard(false);
        }
    });
}

/** Mark a thumbs press as done on every copy of that card on the page. */
export function markFeedback(key, up) {
    for (const el of Array.from(document.querySelectorAll(`.lrn-fbbtn[data-key="${key}"]`))) {
        const mine = el.getAttribute("data-fc") === (up ? "up" : "down");
        el.classList.toggle("on", mine);
        el.disabled = true;
        const group = el.parentElement;
        if (group && mine && !group.querySelector(".lrn-fbthanks")) {
            const note = document.createElement("span");
            note.className = "lrn-fbthanks";
            note.textContent = T("gThanks");
            group.appendChild(note);
        }
    }
}

/** Test seam: forget the module's card / line state between cases. */
export function _resetForTest() {
    cardEl = null;
    cardBtn = null;
    cardKey = "";
    cardVia = "";
    cardData = null;
    pinned = false;
    hlEl = null;
    lineEl = null;
    lineControl = null;
    lineHover = false;
    layer = null;
    heldOver = null;
    hover.cancel();
}
