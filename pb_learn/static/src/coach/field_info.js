/** @odoo-module **/
/* =============================================================================
   LEARNREV P2 — the (i) beside a column, and the card it opens.
   PLAINWORDS P1 — field help AT THE LABEL: point at (i) or a dotted label and the card
   answers "what is this?" with an example; a one-line example under a box
   while it is typed in; a pin that keeps the help open (docked at the side
   on a wide screen) and follows the person field by field; "Show all help".

   NO PRODUCT TEMPLATE IMPORTS THIS (ledger W1). The (i) is laid at run time:
   for every field card whose manifest names an `anchor`, find the anchor
   element (`[data-coach="…"]`), then the first header inside it whose words
   are the card's column (or, for a heading written just above its anchor,
   the heading right before it), append one small button and mark the header
   `.lrn-fhl` (only bare labels get a dotted underline). Idempotent, and re-run after
   the screen redraws — OWL replaces a table's header when its rows reload.

   THE CARD is one element on `document.body`. It opens on:
     hover    the pointer rests on the (i) or bare label for HOVER.open ms (HOVER.
              switch when a card is already open); it stays while the pointer
              is over the trigger, the card, or travelling between them
              (HOVER.grace), and closes when it leaves both — unless pinned.
              Delegated mouse listeners on `document`, capture;
              nothing on a touch-only screen. Hover never moves focus.
     click    on the (i) or bare text keeps the card open until dismissed. A
              click on a sortable header still reaches the header — a
              sortable column keeps sorting (ledger W2); only the (i)'s press
              is swallowed.
   Escape closes it FIRST and swallows the key from every sibling listener
   (`stopImmediatePropagation`, test_assets test_06b); a glossary card and a
   field card never show together; a walkthrough spotlight, a lesson in front
   or the glossary card showing means hover does not open (no pile-ups).

   Keyboard: the (i) is a real <button>; focus returns to it on Escape. The
   card's tabs move with the arrow keys.

   PLAINWORDS P1b — every field reachable where it shows. A manifest field
   may add `labels` (other spellings its label uses on screen; `{n}` stands
   for a number) and `target` (a selector for the element that IS the field
   when no words match: inside the anchor, or page-wide with `:root `), and
   `info: False` (mark the element itself — a chip, a tab, a button — with no
   (i) inside; hover, keyboard focus and a click or tap on a chip
   that is not a button open its card). Every place a field shows is marked
   (one per card or row, at most MAX_PER_FIELD). A one-time hint by the first
   dotted label says the labels have help ("Got it", or the first card
   opened, ends it for good).
   ========================================================================== */
import { T, ic, SP, esc, reduced } from "../engine/runtime";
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
export const HOVER = { open: 320, switch: 80, grace: 160 };
const DEBOUNCE_MS = 120;
const now = () => (typeof performance !== "undefined" && performance.now ? performance.now() : Date.now());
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

/** At most this many places on one screen are marked for one field (one per
 *  card or row: Pay runs draws 54 cards). */
export const MAX_PER_FIELD = 60;

/**
 * PLAINWORDS P1b — a test for a header's words. `spellings` are the column in
 * English and Vietnamese plus the manifest's `labels`; each is compared
 * exactly (case aside). A spelling with `{n}` in it matches a number there,
 * with whatever is written on it ("{n} payslips have no source data" reads
 * "3 payslips have no source data"; "(gap {n})" reads "(gap ₫1,200,000)"):
 * any short run of text holding at least one digit. Accepts a ready matcher.
 */
export function wordMatcher(spellings) {
    if (typeof spellings === "function") {
        return spellings;
    }
    const exact = new Set();
    const res = [];
    for (const s of Array.isArray(spellings) ? spellings : [spellings]) {
        const w = norm(s).toLowerCase();
        if (!w) {
            continue;
        }
        if (w.includes("{n}")) {
            const body = w.split("{n}").map((p) => p.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("[^\\s]*?[0-9][^\\s]*?(?: ?[^\\s0-9a-z]{1,3})?");
            res.push(new RegExp(`^${body}$`));
        } else {
            exact.add(w);
        }
    }
    const fn = (text) => {
        const t = String(text || "").toLowerCase();
        return !!t && (exact.has(t) || res.some((re) => re.test(t)));
    };
    fn.empty = !exact.size && !res.length;
    // The first word of each spelling (its literal part): a label's element
    // always holds a text node with this word, so only those are looked at.
    fn.firsts = [];
    for (const s of Array.isArray(spellings) ? spellings : [spellings]) {
        const w = norm(s).toLowerCase().split("{n}").join(" ").trim().split(" ")[0];
        if (w && !fn.firsts.includes(w)) {
            fn.firsts.push(w);
        }
    }
    return fn;
}

/* A label's words are never longer than this (a whole sentence is not a
   label); longer elements are not read at all. */
const LONGEST = 240;
const CONTROL_TAGS = new Set(["SELECT", "BUTTON", "TEXTAREA"]);
const squash = (t) => String(t).replace(/’/g, "'").replace(/\s+/g, " ").trim();

/* `headerText` without serialising HTML: the element's text nodes joined by
   a space (a tag counts as a space there too), a box's or a button's words
   left out. Same result, a fraction of the cost. */
function wordsOf(el, raw) {
    if (!el.firstElementChild) {
        return squash(raw);
    }
    if (!el.childNodes) {
        return headerText(el);
    }
    const parts = [];
    const walk = (n) => {
        for (const c of n.childNodes) {
            if (c.nodeType === 3) {
                parts.push(c.data);
            } else if (c.nodeType === 1 && !CONTROL_TAGS.has(c.tagName) && c.tagName !== "svg") {
                walk(c);
            }
        }
    };
    walk(el);
    return squash(parts.join(" "));
}

/* The text nodes of one anchor (with their words in lower case), once per
   run; null where the DOM has no TreeWalker (the node test's small DOM,
   which takes the full scan below — same result). */
const WORDS = Symbol("words");
const TEXTS = Symbol("texts");
function textNodes(root, cache) {
    const doc = root.ownerDocument;
    if (!doc || typeof doc.createTreeWalker !== "function" || typeof NodeFilter === "undefined") {
        return null;
    }
    let per = cache && cache.get(TEXTS);
    if (!per) {
        per = new Map();
        if (cache) {
            cache.set(TEXTS, per);
        }
    }
    if (per.has(root)) {
        return per.get(root);
    }
    const out = [];
    const own = ".lrn-coachhost, .lrn-fieldcard, .lrn-fh-hint";
    if (!(root.closest && root.closest(own))) {
        const mixed = !!root.querySelector(own);
        const tw = doc.createTreeWalker(root, NodeFilter.SHOW_TEXT);
        for (let n = tw.nextNode(); n; n = tw.nextNode()) {
            const d = n.data;
            if (!d || !/\S/.test(d) || (mixed && n.parentElement && n.parentElement.closest(own))) {
                continue;
            }
            out.push([n, d.toLowerCase().replace(/’/g, "'")]);
        }
    }
    per.set(root, out);
    return out;
}

/* The candidate headers of one anchor element with their words, worked out
   once per injection run (several fields share an anchor; Pay runs has 54). */
function candidates(root, cache) {
    if (cache && cache.has(root)) {
        return cache.get(root);
    }
    const out = [];
    // Help's own surfaces are never a field's label: checked per element
    // only when one of them is inside this anchor at all (closest() for
    // every span of 54 cards is ~1 ms).
    const own = ".lrn-coachhost, .lrn-fieldcard, .lrn-fh-hint";
    if (root.closest && root.closest(own)) {
        if (cache) {
            cache.set(root, out);
        }
        return out;
    }
    const mixed = !!(root.querySelector && root.querySelector(own));
    for (const el of Array.from(root.querySelectorAll(HEADER_SEL))) {
        // Cheap first: no label is anywhere near this long, and the words
        // of an element with no box or button inside are its textContent
        // (reading innerHTML for every span of 54 cards cost ~8 ms).
        const raw = el.textContent;
        const known = typeof raw === "string";
        if (known && (raw.length > LONGEST || !/\S/.test(raw))) {
            continue;
        }
        if (mixed && el.closest && el.closest(own)) {
            continue;
        }
        out.push([el, (known ? wordsOf(el, raw) : headerText(el)).toLowerCase()]);
    }
    if (cache) {
        cache.set(root, out);
    }
    return out;
}

/**
 * Every header under `root` whose words match (outermost only: a match inside
 * another match is the same label). PLAINWORDS P1: when nothing inside
 * matches, a heading written directly ABOVE the anchor (its previous sibling,
 * e.g. "What should these values do?" over its choices) counts too.
 */
export function findHeaders(root, column, cache) {
    const want = wordMatcher(column);
    if (!root || want.empty || !root.querySelectorAll) {
        return [];
    }
    let hits = [];
    const texts = want.firsts && want.firsts.length ? textNodes(root, cache) : null;
    if (texts) {
        // Fast path (a real page): from each text node holding a spelling's
        // first word, up through its header-like ancestors inside the anchor.
        const seen = new Set();
        const words = cache ? (cache.get(WORDS) || new Map()) : new Map();
        if (cache) {
            cache.set(WORDS, words);
        }
        for (const [node, low] of texts) {
            if (!want.firsts.some((w) => low.includes(w))) {
                continue;
            }
            for (let el = node.parentElement; el && el !== root; el = el.parentElement) {
                if (seen.has(el)) {
                    break;
                }
                seen.add(el);
                if (!el.matches(HEADER_SEL)) {
                    continue;
                }
                const raw = el.textContent || "";
                if (raw.length > LONGEST) {
                    break;
                }
                if (!words.has(el)) {
                    words.set(el, wordsOf(el, raw).toLowerCase());
                }
                if (want(words.get(el))) {
                    hits.push(el);
                }
            }
        }
        hits = hits.filter((h) => !hits.some((o) => o !== h && o.contains(h)));
        hits.sort((a, b) => (a.compareDocumentPosition(b) & 4 ? -1 : 1));
    } else {
        for (const [el, text] of candidates(root, cache)) {
            if (want(text) && !hits.some((h) => h.contains && h.contains(el))) {
                hits.push(el);
            }
        }
    }
    if (!hits.length) {
        const above = root.previousElementSibling;
        const own = String(root.textContent || "");
        if (above && above.matches && above.matches("h2, h3, h4, label")
                && String(above.textContent || "").length <= LONGEST
                && want(wordsOf(above, above.textContent || "").toLowerCase())) {
            hits.push(above);
        } else if (own.length <= LONGEST && root.matches && root.matches(`${HEADER_SEL}, button, a`)
                && want(wordsOf(root, own).toLowerCase())) {
            // PLAINWORDS P1b — the anchor IS the label (a button that reads
            // "Contract"): it carries the words itself.
            hits.push(root);
        }
    }
    return hits;
}

/** The first header under `root` that reads exactly `column` (any of the
 *  given spellings — the English and the Vietnamese), or null. */
export function findHeader(root, column) {
    return findHeaders(root, column)[0] || null;
}

/** Every spelling a field's label may have on screen: the column (EN, VI)
 *  and the manifest's `labels` (PLAINWORDS P1b). */
export function spellings(card) {
    const out = [card.column];
    for (const c of [...(card.columns || []), ...(card.labels || [])]) {
        if (c && !out.includes(c)) {
            out.push(c);
        }
    }
    return out;
}

/**
 * PLAINWORDS P1b — the elements a field's `target` selector names: inside
 * each anchor element (the anchor itself counts when it matches), or across
 * the whole page when the selector starts with `:root `. Help's own surfaces
 * never count.
 */
export function targetEls(doc, anchors, target) {
    const sel = String(target || "").trim();
    if (!sel) {
        return [];
    }
    const out = [];
    const add = (el) => {
        if (el && !out.includes(el) && !(el.closest && el.closest(".lrn-coachhost, .lrn-fieldcard, .lrn-fh-hint"))) {
            out.push(el);
        }
    };
    try {
        if (sel.startsWith(":root ")) {
            for (const el of Array.from(doc.querySelectorAll(sel.slice(6).trim()))) {
                add(el);
            }
        } else {
            for (const a of anchors) {
                if (a.matches && a.matches(sel)) {
                    add(a);
                }
                for (const el of Array.from(a.querySelectorAll(sel))) {
                    add(el);
                }
            }
        }
    } catch {
        return [];
    }
    return out;
}

/* A target that cannot hold an (i): a box, a picture. It is marked itself
   (dotted, hoverable, focusable) and gets no (i) inside. */
const NO_INFO_TAGS = ["INPUT", "SELECT", "TEXTAREA", "IMG", "HR", "BR", "SVG", "CANVAS", "IFRAME", "VIDEO"];
const FOCUSABLE_TAGS = ["A", "BUTTON", "INPUT", "SELECT", "TEXTAREA"];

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
    if (focusLabels.has(header) && next?.matches?.('[role="group"], [role="switch"], .pbgs-choices')) {
        return next;
    }
    if (next?.matches?.(CONTROL_SEL)) {
        return next;
    }
    // A label can wrap a formatted number or a select with an icon.
    // Restrict the search to its own label so adjacent fields stay separate.
    return focusLabels.has(header) ? header.closest?.("label")?.querySelector?.(CONTROL_SEL) || null : null;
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
        this.pendingEl = null;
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
        if (st.open && !st.pinned && st.via !== "hover") {
            return; // An explicit choice wins over an incidental hover.
        }
        // The open card's own place: stay. Another place of the same field
        // (one per card on Pay runs): the card moves there, like a switch.
        if (st.open && st.key === key && (!st.el || st.el === h)) {
            this.cancelClose();
            this.cancelOpen();
            return;
        }
        if ((this.pending === key && this.pendingEl === h) || this.d.blocked()) {
            return;
        }
        this.cancelOpen();
        this.pending = key;
        this.pendingEl = h;
        this.openT = this._set(() => {
            this.openT = null;
            this.pending = "";
            this.pendingEl = null;
            if (h.isConnected !== false && !this.d.blocked()) {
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
        if (h && this.pending === h.getAttribute("data-lrn-fhl") && this.pendingEl === h) {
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
    const out = { added: 0, present: 0, missing: [], marked: 0 };
    const cache = new Map();
    for (const card of fields || []) {
        if (!card || !card.key || !(card.anchor || card.target)) {
            continue;
        }
        // PLAINWORDS P1b — every place the field shows (one per card or
        // row), by its words first (the column, EN or VI, and `labels`),
        // else by its `target` selector.
        const anchors = card.anchor ? Array.from(doc.querySelectorAll(`[data-coach="${card.anchor}"]`)) : [];
        const want = wordMatcher(spellings(card));
        let headers = [];
        for (const anchor of anchors) {
            for (const h of findHeaders(anchor, want, cache)) {
                if (!headers.includes(h)) {
                    headers.push(h);
                }
            }
            if (headers.length >= MAX_PER_FIELD) {
                break;
            }
        }
        if (!headers.length && card.target) {
            headers = targetEls(doc, anchors, card.target);
        }
        // An element another field already holds stays that field's.
        headers = headers.filter((h) => {
            const owner = h.getAttribute && h.getAttribute("data-lrn-fhl");
            return !owner || owner === card.key;
        }).slice(0, MAX_PER_FIELD);
        if (!headers.length) {
            out.missing.push(card.key);
            continue;
        }
        for (const header of headers) {
            out.marked += 1;
            if (layOne(doc, header, card, onOpen)) {
                out.added += 1;
            } else {
                out.present += 1;
            }
        }
    }
    return out;
}

/** Does this marked element carry no (i) of its own (a box, a picture, or a
 *  field whose manifest says `info: False` — a small chip)? */
function bareTarget(header, card) {
    return card.info === false || NO_INFO_TAGS.includes(String(header.tagName || "").toUpperCase());
}

/* The button or link a marked place sits in (the keyboard stops there). */
const HOST_SEL = "button, a[href], [role='button'], [role='tab']";
function hostOf(el) {
    const up = el && el.parentElement;
    return up && up.closest ? up.closest(HOST_SEL) : null;
}

// Country-specific headings and status words can vary for each occurrence.
export function fieldTitle(card, header) {
    return (card.use_heading && header && (header.textContent || "").trim()) || card.column;
}

/* Mark one place and give it its (i) (once). True when something was added. */
function layOne(doc, header, card, onOpen) {
    markHeader(header, card.key);
    if (card.focus_help) {
        focusLabels.add(header);
    }
    if (bareTarget(header, card)) {
        // Hover works on the element itself; a keyboard reaches it by Tab
        // (focus opens the card, as a tooltip does).
        const fresh = !header.classList.contains("lrn-fhl-bare");
        header.classList.add("lrn-fhl-bare");
        const tag = String(header.tagName || "").toUpperCase();
        // Inside a button or a link, the keyboard already stops on that
        // control; focusing it opens the card (handleFocusIn).
        const host = hostOf(header);
        if (!host && !FOCUSABLE_TAGS.includes(tag) && !header.hasAttribute("tabindex")) {
            header.setAttribute("tabindex", "0");
            header.setAttribute("data-lrn-fhl-tab", "1");
        }
        if (!header.hasAttribute("aria-label") && !header.hasAttribute("data-lrn-fhl-aria")
                && !["INPUT", "SELECT", "TEXTAREA"].includes(tag)) {
            header.setAttribute("data-lrn-fhl-aria", "1");
            header.setAttribute("aria-description", `${T("explainField")}${SP}${fieldTitle(card, header)}`);
        }
        if (fresh) {
            noteDefault(controlFor(header));
        }
        return fresh;
    }
    if (header.querySelector(`.lrn-i[data-learn-field="${card.key}"]`)) {
        return false;
    }
    // A native button inside a label can become its first form control.
    // Clicking an employee suggestion then activates help instead of the
    // search box. Use the same keyboard-accessible icon as in clickable tiles.
    const nested = !!(header.closest && header.closest("label, button, a, [role='button']"));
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
    const label = `${T("explainField")}${SP}${fieldTitle(card, header)}`;
    btn.setAttribute("aria-label", label);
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
    // The box's value as the screen drew it ("Use the example" offers
    // itself only while it is untouched).
    noteDefault(controlFor(header));
    return true;
}

function markHeader(header, key) {
    if (header.classList) {
        header.classList.add("lrn-fhl");
    }
    if (header.setAttribute && header.getAttribute("data-lrn-fhl") !== key) {
        header.setAttribute("data-lrn-fhl", key);
    }
}

/* Undo what marking added to an element. */
function unmark(el) {
    focusLabels.delete(el);
    el.classList.remove("lrn-fhl", "lrn-fhl-on", "lrn-fhl-pulse", "lrn-fhl-bare");
    el.removeAttribute("data-lrn-fhl");
    if (el.getAttribute("data-lrn-fhl-tab")) {
        el.removeAttribute("tabindex");
        el.removeAttribute("data-lrn-fhl-tab");
    }
    if (el.getAttribute("data-lrn-fhl-aria")) {
        el.removeAttribute("aria-description");
        el.removeAttribute("data-lrn-fhl-aria");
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
            unmark(el);
        }
    }
}

/** The marked header of a field on this page, or null: the place the open
 *  card belongs to when it is this field's (a field can show in many places),
 *  else the first. */
export function helpHeader(key, doc) {
    const d = doc || document;
    if (key && key === cardKey && cardHeader && cardHeader.isConnected
            && cardHeader.getAttribute && cardHeader.getAttribute("data-lrn-fhl") === key) {
        return cardHeader;
    }
    return key && d.querySelector ? d.querySelector(`.lrn-fhl[data-lrn-fhl="${key}"]`) : null;
}

/** The (i) of a marked place, or the place itself when it has none. */
function pressTarget(header, key) {
    return (header && header.querySelector(`.lrn-i[data-learn-field="${key}"]`)) || header || null;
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
export function affectsFieldSurface(record, actionRoot) {
    if (actionRoot.contains(record.target)) {
        return true;
    }
    // Some product drawers are rendered into the body, outside the action.
    // Ignore the Guide's own dialogs so opening help never schedules itself.
    const productDialog = '[role="dialog"]:not(.lrn-fieldcard):not(.lrn-coachhost [role="dialog"])';
    if (record.target.closest?.(productDialog)) {
        return true;
    }
    return [...record.addedNodes, ...record.removedNodes].some((node) =>
        node.matches?.(productDialog) || node.querySelector?.(productDialog));
}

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
        const t0 = now();
        this.last = injectInfo(this.doc, fields, this.onOpen);
        this.last.ms = now() - t0;
        if (this.last.marked && layer === this) {
            maybeHint();
        }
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

    /** Open `key`'s card the way its (i) would (`via`: hover, focus, line,
     *  kbd). `at`: the marked place it was opened from (a field can show in
     *  many places — the card goes by the one pointed at). */
    openKey(key, via, at) {
        const header = (at && at.isConnected !== false && at.getAttribute
            && at.getAttribute("data-lrn-fhl") === key) ? at : helpHeader(key, this.doc);
        const btn = pressTarget(header, key);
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
        this.observer = new MutationObserver((records) => {
            if (!records.some((r) => affectsFieldSurface(r, root))) {
                return;
            }
            clearTimeout(this.timer);
            this.timer = setTimeout(() => this.run(), DEBOUNCE_MS);
        });
        this.observer.observe(this.doc.body, { childList: true, subtree: true });
    }

    stop() {
        clearTimeout(this.timer);
        if (this.observer) {
            this.observer.disconnect();
            this.observer = null;
        }
        removeInfo(this.doc);
        if (layer === this) {
            dismissHint(false);
            layer = null;
            pointerPlace = null;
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
let cardHeader = null;
let refocusing = null;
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
    return { open: fieldCardOpen(), key: cardKey, via: cardVia, pinned, el: cardHeader };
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
    leaveInlineCard();
    cardEl.classList.remove("in", "lrn-fc-docked");
    document.body.classList.remove("lrn-help-docked");
    pinned = false;
    setHighlight(null);
    const btn = cardBtn;
    const from = cardVia;
    cardBtn = null;
    cardHeader = null;
    cardKey = "";
    cardVia = "";
    cardData = null;
    if (refocus && btn && btn.isConnected) {
        // A marked place with no (i) opens its card on focus: this focus is
        // the way back, not a new request.
        refocusing = btn;
        btn.focus();
        refocusing = null;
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

/* A label's own box: the words (and its (i)), not the block it fills — a
   full-width heading or line ("What stops approval") must not push the card
   off as if the label were 1,200 px wide. */
function labelRect(el) {
    const box = rectOf(el);
    try {
        const doc = el.ownerDocument;
        if (doc && doc.createRange && !["INPUT", "SELECT", "TEXTAREA", "BUTTON"].includes(el.tagName)) {
            const range = doc.createRange();
            range.selectNodeContents(el);
            const r = range.getBoundingClientRect();
            if (r && r.width > 0 && r.height > 0) {
                return { left: r.left, top: r.top, right: r.right, bottom: r.bottom, width: r.width, height: r.height };
            }
        }
    } catch {
        // No range here: the element's box.
    }
    return box;
}

function unionRect(a, b) {
    if (!a) { return b; }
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
function leaveInlineCard() {
    if (cardEl.classList.contains("lrn-fc-inline")) {
        cardEl.classList.remove("lrn-fc-inline");
        document.body.appendChild(cardEl);
    }
}

function place() {
    if (!fieldCardOpen() || cardEl.classList.contains("lrn-fc-docked")) {
        return;
    }
    // Repeated rows share a key. Keep the card beside the row that opened it.
    const header = (cardHeader?.isConnected && cardHeader) || helpHeader(cardKey) || (cardBtn && cardBtn.isConnected ? cardBtn : null);
    if (!header) {
        return;
    }
    // A tall editor may leave no free space in the viewport. Let its
    // heading opt into normal document flow instead of covering the editor.
    const inline = cardData?.focus_help && header.closest?.("[data-help-inline]");
    if (inline) {
        if (inline.nextElementSibling !== cardEl) {
            inline.insertAdjacentElement("afterend", cardEl);
        }
        cardEl.classList.add("lrn-fc-inline");
        cardEl.classList.remove("above");
        cardEl.style.left = cardEl.style.top = cardEl.style.width = cardEl.style.maxHeight = "";
        return;
    }
    leaveInlineCard();
    const control = controlFor(header);
    const line = control && lineEl && lineEl.isConnected && lineEl.dataset.key === cardKey ? lineEl : null;
    const view = { w: window.innerWidth, h: window.innerHeight };
    // Width first: the height depends on it.
    const region = cardData?.focus_help && header.closest?.("[data-help-region]");
    const anchorRect = cardData?.focus_help ? rectOf(region || header) : labelRect(header);
    const firstRow = header.tagName === "SUMMARY" && header.parentElement?.open && header.nextElementSibling;
    const protectedRect = unionRect(region ? anchorRect : null,
        unionRect(control ? rectOf(control) : null, firstRow ? rectOf(firstRow) : null));
    const at0 = placeCard({ anchor: anchorRect, control: null, card: { h: 0 }, view, dock: dockWidth() });
    cardEl.style.width = `${at0.width}px`;
    cardEl.style.maxHeight = "";
    const at = placeCard({
        anchor: anchorRect,
        control: protectedRect ? unionRect(protectedRect, line ? rectOf(line) : null) : null,
        card: { h: cardEl.offsetHeight || 320 },
        view,
        dock: dockWidth(),
    });
    // When neither side fits, scroll the card within the larger free space.
    if (cardData?.focus_help && at.side !== "beside") {
        const above = anchorRect.top - 16;
        const bottom = Math.max(anchorRect.bottom, protectedRect?.bottom || 0);
        const below = view.h - bottom - 16;
        if (cardEl.offsetHeight > Math.max(above, below)) {
            cardEl.style.maxHeight = `${Math.max(0, above, below)}px`;
            at.side = above > below ? "above" : "below";
            at.top = above > below ? 8 : bottom + 8;
        }
    }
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
    const displayed = { ...cardData, column: fieldTitle(cardData, cardHeader) };
    el.setAttribute("aria-label", displayed.column || "");
    el.innerHTML = fieldCardHTML(displayed, {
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
        leaveInlineCard();
        const navbar = document.querySelector(".o_main_navbar");
        const top = navbar ? Math.max(0, Math.round(navbar.getBoundingClientRect().bottom)) : 0;
        document.documentElement.style.setProperty("--lrn-dock-top", `${top}px`);
        el.style.left = "";
        el.style.top = "";
        el.style.width = "";
        el.style.maxHeight = "";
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
    if (via !== "hover") {
        hover.cancel();
    }
    const at = closestOf(btn, HL_SEL);
    if (fieldCardOpen() && cardKey === card.key && at && cardHeader && at !== cardHeader) {
        // PLAINWORDS P1b — the same field in another place (another card on
        // Pay runs): the open card moves there and stays open.
        cardHeader = at;
        cardBtn = btn;
        cardVia = pinned ? cardVia : via;
        draw();
        return;
    }
    if (fieldCardOpen() && cardKey === card.key) {
        if (via === "click" || via === "line") {
            if (cardVia === "hover" || cardVia === "focus" || cardVia === "kbd") {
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
    // The first card a person opens: they found the help, the hint is done.
    dismissHint(true);
    handler = opts.onAction || null;
    cardKey = card.key;
    cardData = card;
    cardOpts = { watch: !!opts.watch };
    cardBtn = btn;
    cardHeader = at;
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

// ------------------------------------------- the one-time hint (P1b S3)
/* The first time a person lands on a screen with field help, a small quiet
   note by the first marked label says the dotted labels have help, with
   "Got it". Never again after "Got it" or after the first card they open
   (per person, in this browser; a blocked storage simply shows it again). */
let hintEl = null;
let hintAt = null;
export const HINT_STORE = "pb_learn.fieldHelpHint";
/* Never under the top bar. */
const HINT_TOP_MIN = 56;

function hintStoreKey() {
    return `${HINT_STORE}.${(layer && layer.opts && layer.opts.user) || "0"}`;
}

/** Has this person seen the hint through (Got it, or a card opened)? */
export function hintDone() {
    try {
        return window.localStorage.getItem(hintStoreKey()) === "1";
    } catch {
        return false;
    }
}

/** The hint on the page, or null. */
export function fieldHint() {
    return hintEl && hintEl.isConnected ? hintEl : null;
}

function firstVisibleMark() {
    const view = { w: window.innerWidth || 0, h: window.innerHeight || 0 };
    for (const el of Array.from(document.querySelectorAll(HL_SEL))) {
        const r = el.getBoundingClientRect ? el.getBoundingClientRect() : null;
        if (r && r.width > 0 && r.height > 0 && r.bottom > 0 && r.top < view.h) {
            return el;
        }
    }
    return null;
}

function placeHint() {
    if (!fieldHint()) {
        return;
    }
    if (!hintAt || !hintAt.isConnected) {
        hintAt = firstVisibleMark();
        if (!hintAt) {
            return;
        }
    }
    const r = hintAt.getBoundingClientRect();
    const w = Math.min(320, (window.innerWidth || 360) - 2 * EDGE);
    // Width first: the height (how many lines the words wrap to) follows it.
    hintEl.style.width = `${w}px`;
    const h = hintEl.offsetHeight || 64;
    // Above the label first: below it sits the label's own box or value,
    // which the hint must never cover (walk: it hid the scheme picker).
    const above = r.top - h - 8;
    // Some editors have a sticky action bar below the app navigation.
    const bar = document.querySelector("[data-learn-sticky-header]");
    // Reserve the hub heading even if its video button is still loading.
    const heading = document.querySelector(".pbhub:not(.pbhub-off) > .pbhub-location");
    const minimum = Math.max(HINT_TOP_MIN, (bar?.getBoundingClientRect().bottom || 0) + 8,
        (heading?.getBoundingClientRect().bottom || 0) + 8);
    const top = above >= minimum ? above : Math.max(minimum, r.bottom + 8);
    const left = Math.max(EDGE, Math.min(r.left, (window.innerWidth || 0) - w - EDGE));
    hintEl.style.left = `${Math.round(left)}px`;
    hintEl.style.top = `${Math.round(top)}px`;
}

/** Show the hint when it is due (the layer calls this after each run). */
export function maybeHint() {
    if (!layer || layer.blocked() || hintDone()) {
        return null;
    }
    if (fieldHint()) {
        placeHint();
        return hintEl;
    }
    const at = firstVisibleMark();
    if (!at) {
        return null;
    }
    hintAt = at;
    hintEl = document.createElement("div");
    hintEl.className = "lrn-fh-hint";
    hintEl.setAttribute("role", "status");
    hintEl.innerHTML = `${ic("info")}<span>${esc(T("fhHint"))}</span>`
        + `<button type="button" class="lrn-fh-hintok" data-fhhint="1">${esc(T("fhGotIt"))}</button>`;
    document.body.appendChild(hintEl);
    placeHint();
    return hintEl;
}

/** Take the hint away; `remember`: never show it again for this person. */
export function dismissHint(remember) {
    if (remember && layer) {
        try {
            window.localStorage.setItem(hintStoreKey(), "1");
        } catch {
            // No storage (a private window): it may show again; harmless.
        }
    }
    if (hintEl && hintEl.isConnected) {
        hintEl.remove();
    }
    hintEl = null;
    hintAt = null;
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

// Opt-in fields also respond on the input itself. Discard stale associations
// after a screen change, without adding listeners to product components.
const focusLabels = new WeakSet();
const BARE_SEL = ".lrn-fhl-bare[data-lrn-fhl]";
const EDIT_SEL = "input, select, textarea, [contenteditable=true]";

// A block heading can cover an entire row. Measure just the rendered text
// fragments, including wrapped lines, without rewriting the product DOM.
function bareLabelAt(ev) {
    const label = closestOf(ev.target, BARE_SEL);
    if (!label || closestOf(ev.target, EDIT_SEL)) {
        return null;
    }
    const doc = label.ownerDocument;
    if (!doc?.createRange || ev.clientX == null) {
        return label;
    }
    const text = doc.createTreeWalker(label, NodeFilter.SHOW_TEXT);
    const range = doc.createRange();
    for (let node = text.nextNode(); node; node = text.nextNode()) {
        if (!node.data.trim() || !node.parentElement.contains(ev.target) && !ev.target.contains(node)) {
            continue;
        }
        range.selectNodeContents(node);
        for (const r of range.getClientRects()) {
            if (ev.clientX >= r.left && ev.clientX < r.right && ev.clientY >= r.top && ev.clientY < r.bottom) {
                return label;
            }
        }
    }
    return null;
}

function passiveLabel(label) {
    return label && !label.matches(HOST_SEL) && !hostOf(label);
}

const hover = new HoverIntent({
    open: (key, h) => layer && layer.openKey(key, "hover", h),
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
    if (t.closest && t.closest("[data-fhhint]")) {
        ev.preventDefault();
        dismissHint(true);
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
    // Never take a button, link or editor's click away from the product.
    const bare = layer && bareLabelAt(ev);
    if (passiveLabel(bare) && !closestOf(t, HOST_SEL) && !layer.blocked()) {
        ev.preventDefault();
        layer.openKey(bare.getAttribute("data-lrn-fhl"), "click", bare);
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
    pointerFocus = false;
    const bare = closestOf(ev.target, BARE_SEL);
    if ((ev.key === "Enter" || ev.key === " ") && bare === ev.target && passiveLabel(bare)
            && !bare.matches(EDIT_SEL) && layer && !layer.blocked()) {
        ev.preventDefault();
        if (!ev.repeat) {
            layer.openKey(bare.getAttribute("data-lrn-fhl"), "click", bare);
        }
        return;
    }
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

// Only a real move can start a preview. A reflow can send mouseover
// without a move. Moving from text to blank space may send no mouseout.
let pointerPlace = null;
let pointerFocus = false;
function moveTo(place) {
    if (place === pointerPlace) {
        return;
    }
    if (pointerPlace) {
        hover.out(pointerPlace, place);
    }
    pointerPlace = place;
    if (place) {
        hover.over(place);
    }
}

export function handleMove(ev) {
    if (!layer) {
        return;
    }
    moveTo(closestOf(ev.target, ".lrn-fieldcard, .lrn-i[data-learn-field]") || bareLabelAt(ev));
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
    const card = closestOf(ev.target, ".lrn-fieldcard");
    if (card) {
        moveTo(card);
    }
}

export function handleOut(ev) {
    if (lineEl && lineEl.contains && lineEl.contains(ev.target)
            && !(ev.relatedTarget && lineEl.contains(ev.relatedTarget))) {
        lineHover = false;
        maybeDropLine();
    }
    if (!pointerPlace?.contains(ev.relatedTarget)) {
        moveTo(closestOf(ev.relatedTarget, ".lrn-fieldcard"));
    }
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
    // PLAINWORDS P1b — a marked place with no (i) (a chip, a box): reached
    // by Tab, its card opens on keyboard focus, as a tooltip does.
    const bare = t.classList && t.classList.contains("lrn-fhl-bare") && t.getAttribute("data-lrn-fhl") ? t
        : (t.querySelector && t.matches && t.matches(HOST_SEL)
           ? t.querySelector(".lrn-fhl-bare[data-lrn-fhl]") : null);
    if (bare && refocusing !== t && keyboardFocus(t) && !layer.blocked()) {
        layer.openKey(bare.getAttribute("data-lrn-fhl"), "kbd", bare);
    }
    const info = t.closest?.(".lrn-i[data-learn-field]");
    const header = info ? info.closest(HL_SEL) : headerForControl(t, layer.doc);
    const keyHere = header?.getAttribute("data-lrn-fhl");
    if (keyHere && (info || layer.card(keyHere)?.focus_help) && refocusing !== t && keyboardFocus(t) && !layer.blocked()) {
        layer.openKey(keyHere, "kbd", header);
    }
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

export function handleFocusOut(ev) {
    // After the focus has landed (the related target is not always known).
    setTimeout(maybeDropLine, 0);
    const from = ev && ev.target;
    if (from && fieldCardOpen() && cardVia === "kbd" && !pinned
            && (from === cardHeader || controlFor(cardHeader)?.contains?.(from) || from === controlFor(cardHeader) || cardHeader?.contains?.(from) || (from.contains && from.contains(cardHeader)))) {
        setTimeout(() => {
            const now = document.activeElement;
            if (fieldCardOpen() && cardVia === "kbd" && !pinned && now !== cardHeader && now !== controlFor(cardHeader) && !controlFor(cardHeader)?.contains?.(now) && !cardHeader?.contains?.(now)
                    && !(now && hostOf(cardHeader) === now)
                    && !(now && cardEl && cardEl.contains(now))) {
                closeFieldCard(false);
            }
        }, 0);
    }
}

/* Focus that came from the keyboard (a press of the mouse on a chip is the
   chip's own business). */
function keyboardFocus(el) {
    // Text inputs can match :focus-visible even after a mouse click or tap.
    if (pointerFocus) {
        return false;
    }
    try {
        return el.matches(":focus-visible");
    } catch {
        return true;
    }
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
    document.addEventListener("pointerdown", () => { pointerFocus = true; }, true);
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
    window.addEventListener("scroll", () => placeHint(), { capture: true, passive: true });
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
    cardHeader = null;
    refocusing = null;
    cardKey = "";
    cardVia = "";
    cardData = null;
    pinned = false;
    hlEl = null;
    lineEl = null;
    lineControl = null;
    lineHover = false;
    layer = null;
    pointerPlace = null;
    pointerFocus = false;
    hintEl = null;
    hintAt = null;
    hover.cancel();
}
