/**
 * PLAINWORDS P1 — just enough of a browser DOM to run coach/field_info.js in
 * node: elements with attributes, classes, a parent and children; innerHTML
 * (a small parser, enough for the field card's own markup); compound
 * selectors (tag, .class, [attr], [attr=value], :not(…)), selector lists and
 * `:scope > …`; closest / matches / querySelector(All); events with bubbling
 * through `dispatchEvent`; focus and `activeElement`; a settable layout rect.
 * No dependency: node only.
 */
const VOID = new Set(["input", "br", "img", "hr", "meta", "link", "use", "path", "circle", "line", "polyline", "polygon", "rect", "ellipse"]);

class ClassList {
    constructor(el) { this.el = el; }
    _get() { return (this.el.getAttribute("class") || "").split(/\s+/).filter(Boolean); }
    _set(list) { this.el.setAttribute("class", list.join(" ")); }
    contains(c) { return this._get().includes(c); }
    add(...cs) { const l = this._get(); for (const c of cs) { if (!l.includes(c)) { l.push(c); } } this._set(l); }
    remove(...cs) { this._set(this._get().filter((c) => !cs.includes(c))); }
    toggle(c, force) {
        const on = force === undefined ? !this.contains(c) : !!force;
        if (on) { this.add(c); } else { this.remove(c); }
        return on;
    }
}

function parseCompound(sel) {
    // tag? (.class | [attr(=v)?] | :not(...))*
    const out = { tag: null, classes: [], attrs: [], nots: [] };
    let s = sel.trim();
    const tag = /^([a-zA-Z][a-zA-Z0-9-]*|\*)/.exec(s);
    if (tag) { out.tag = tag[1] === "*" ? null : tag[1].toLowerCase(); s = s.slice(tag[0].length); }
    while (s.length) {
        let m;
        if ((m = /^\.([\w-]+)/.exec(s))) { out.classes.push(m[1]); }
        else if ((m = /^\[([\w:-]+)(?:=(?:"([^"]*)"|'([^']*)'|([^\]]*)))?\]/.exec(s))) {
            out.attrs.push([m[1], m[2] !== undefined ? m[2] : (m[3] !== undefined ? m[3] : m[4])]);
        } else if ((m = /^:not\(([^()]*)\)/.exec(s))) { out.nots.push(parseCompound(m[1])); }
        else { throw new Error(`mini_dom: selector not supported: ${sel}`); }
        s = s.slice(m[0].length);
    }
    return out;
}

function splitList(sel) {
    const out = [];
    let depth = 0, cur = "";
    for (const ch of sel) {
        if (ch === "(") { depth += 1; }
        if (ch === ")") { depth -= 1; }
        if (ch === "," && !depth) { out.push(cur.trim()); cur = ""; } else { cur += ch; }
    }
    if (cur.trim()) { out.push(cur.trim()); }
    return out;
}

function matchCompound(el, c) {
    if (!el || !el.tagName) { return false; }
    if (c.tag && el.tagName.toLowerCase() !== c.tag) { return false; }
    for (const k of c.classes) { if (!el.classList.contains(k)) { return false; } }
    for (const [k, v] of c.attrs) {
        if (!el.hasAttribute(k)) { return false; }
        if (v !== undefined && el.getAttribute(k) !== v) { return false; }
    }
    for (const n of c.nots) { if (matchCompound(el, n)) { return false; } }
    return true;
}

/** "A B" (descendant) chains: the last part on the element, the others on
 *  its ancestors, right to left. */
function splitChain(sel) {
    const out = [];
    let depth = 0, cur = "";
    for (const ch of sel.trim()) {
        if (ch === "(" || ch === "[") { depth += 1; }
        if (ch === ")" || ch === "]") { depth -= 1; }
        if (/\s/.test(ch) && !depth) { if (cur) { out.push(cur); cur = ""; } } else { cur += ch; }
    }
    if (cur) { out.push(cur); }
    return out;
}

function matchChain(el, sel) {
    const parts = splitChain(sel).map(part => part === ">" ? part : parseCompound(part));
    if (!matchCompound(el, parts[parts.length - 1])) { return false; }
    let n = el.parentElement;
    for (let i = parts.length - 2; i >= 0; i -= 1) {
        if (parts[i] === ">") {
            if (!matchCompound(n, parts[--i])) { return false; }
        } else {
            while (n && !matchCompound(n, parts[i])) { n = n.parentElement; }
        }
        if (!n) { return false; }
        n = n.parentElement;
    }
    return true;
}

export class El {
    constructor(doc, tag) {
        this.ownerDocument = doc;
        this.tagName = String(tag).toUpperCase();
        this._attrs = new Map();
        this.children = [];
        this.parentElement = null;
        this.classList = new ClassList(this);
        this.listeners = {};
        this.style = { setProperty: (k, v) => { this.style[k] = v; } };
        this._text = "";
        this.rect = { left: 0, top: 0, width: 0, height: 0 };
        this.events = [];
        this.scrolled = 0;
        this.value = "";
        this.disabled = false;
        this.readOnly = false;
        const self = this;
        this.dataset = new Proxy({}, {
            get(_t, k) { return self.getAttribute(`data-${String(k).replace(/[A-Z]/g, (m) => `-${m.toLowerCase()}`)}`) ?? undefined; },
            set(_t, k, v) { self.setAttribute(`data-${String(k).replace(/[A-Z]/g, (m) => `-${m.toLowerCase()}`)}`, v); return true; },
        });
    }
    getAttribute(k) { return this._attrs.has(k) ? this._attrs.get(k) : null; }
    setAttribute(k, v) { this._attrs.set(k, String(v)); }
    removeAttribute(k) { this._attrs.delete(k); }
    hasAttribute(k) { return this._attrs.has(k); }
    get className() { return this.getAttribute("class") || ""; }
    set className(v) { this.setAttribute("class", v); }
    get id() { return this.getAttribute("id") || ""; }
    set id(v) { this.setAttribute("id", v); }
    get type() { return this.getAttribute("type") || ""; }
    set type(v) { this.setAttribute("type", v); }
    get hidden() { return this.hasAttribute("hidden"); }
    set hidden(v) { if (v) { this.setAttribute("hidden", ""); } else { this.removeAttribute("hidden"); } }
    get isConnected() {
        let n = this;
        while (n.parentElement) { n = n.parentElement; }
        return n === this.ownerDocument.documentElement;
    }
    appendChild(c) {
        if (c.parentElement) { c.remove(); }
        this.children.push(c);
        c.parentElement = this;
        return c;
    }
    insertAdjacentElement(where, c) {
        if (where !== "afterend" || !this.parentElement) { throw new Error("mini_dom: afterend only"); }
        if (c.parentElement) { c.remove(); }
        const sib = this.parentElement.children;
        sib.splice(sib.indexOf(this) + 1, 0, c);
        c.parentElement = this.parentElement;
        return c;
    }
    remove() {
        if (this.parentElement) {
            const sib = this.parentElement.children;
            sib.splice(sib.indexOf(this), 1);
            this.parentElement = null;
        }
    }
    get nextElementSibling() {
        const p = this.parentElement;
        const sib = p ? p.children.filter((c) => c.tagName !== "#TEXT") : [];
        return sib[sib.indexOf(this) + 1] || null;
    }
    get previousElementSibling() {
        const p = this.parentElement;
        const sib = p ? p.children.filter((c) => c.tagName !== "#TEXT") : [];
        const i = sib.indexOf(this);
        return i > 0 ? sib[i - 1] : null;
    }
    contains(x) {
        for (let n = x; n; n = n.parentElement) { if (n === this) { return true; } }
        return false;
    }
    matches(sel) { return splitList(sel).some((s) => matchChain(this, s)); }
    closest(sel) {
        for (let n = this; n; n = n.parentElement) { if (n.matches && n.matches(sel)) { return n; } }
        return null;
    }
    _descendants() {
        const out = [];
        const walk = (n) => { for (const c of n.children) { out.push(c); walk(c); } };
        walk(this);
        return out;
    }
    querySelectorAll(sel) {
        const scope = /^:scope\s*>\s*(.+)$/.exec(sel.trim());
        if (scope) { return this.children.filter((c) => c.matches(scope[1])); }
        return this._descendants().filter((c) => c.matches(sel));
    }
    querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
    getElementById(id) { return this._descendants().find((c) => c.id === id) || null; }
    get textContent() { return this._text + this.children.map((c) => c.textContent).join(""); }
    set textContent(v) { this.children = []; this._text = String(v); }
    get innerHTML() {
        return this._text + this.children.map((c) => c.outerHTML).join("");
    }
    set innerHTML(html) {
        for (const c of this.children) { c.parentElement = null; }
        this.children = [];
        this._text = "";
        parseInto(this, String(html));
    }
    get outerHTML() {
        if (this.tagName === "#TEXT") { return this._text; }
        const t = this.tagName.toLowerCase();
        const attrs = [...this._attrs].map(([k, v]) => (v === "" ? ` ${k}` : ` ${k}="${v}"`)).join("");
        return VOID.has(t) && !this.children.length ? `<${t}${attrs}/>` : `<${t}${attrs}>${this.innerHTML}</${t}>`;
    }
    getBoundingClientRect() {
        const r = this.rect;
        return { left: r.left, top: r.top, width: r.width, height: r.height, right: r.left + r.width, bottom: r.top + r.height };
    }
    get offsetWidth() { return this.rect.width; }
    get offsetHeight() { return this.rect.height; }
    addEventListener(t, f) { (this.listeners[t] = this.listeners[t] || []).push(f); }
    removeEventListener(t, f) { this.listeners[t] = (this.listeners[t] || []).filter((x) => x !== f); }
    dispatchEvent(ev) {
        this.events.push(ev.type);
        const e = ev;
        if (!("target" in e) || !e.target) { try { Object.defineProperty(e, "target", { value: this, configurable: true }); } catch { e.target = this; } }
        for (let n = this; n; n = e.bubbles ? n.parentElement : null) {
            for (const f of n.listeners[e.type] || []) { f(e); }
            if (!e.bubbles) { break; }
        }
        return true;
    }
    focus() { this.ownerDocument.activeElement = this; }
    blur() { if (this.ownerDocument.activeElement === this) { this.ownerDocument.activeElement = this.ownerDocument.body; } }
    scrollIntoView() { this.scrolled += 1; }
    click() { this.ownerDocument.fire("click", this); }
    get options() { return this.children.filter((c) => c.tagName === "OPTION").map((o) => ({ value: o.getAttribute("value") ?? o.textContent })); }
}

function parseAttrs(el, src) {
    const re = /([\w:-]+)(?:\s*=\s*"([^"]*)")?/g;
    let m;
    while ((m = re.exec(src))) { el.setAttribute(m[1], m[2] === undefined ? "" : m[2]); }
}

function parseInto(root, html) {
    const re = /<(\/?)([a-zA-Z][\w-]*)((?:\s+[\w:-]+(?:\s*=\s*"[^"]*")?)*)\s*(\/?)>|([^<]+)/g;
    const stack = [root];
    let m;
    while ((m = re.exec(html))) {
        const top = stack[stack.length - 1];
        if (m[5] !== undefined) {
            if (m[5].trim()) {
                const t = new El(root.ownerDocument, "#text");
                t._text = m[5];
                t.tagName = "#TEXT";
                t.matches = () => false;
                top.appendChild(t);
            }
            continue;
        }
        const tag = m[2].toLowerCase();
        if (m[1]) {
            for (let i = stack.length - 1; i > 0; i -= 1) {
                if (stack[i].tagName.toLowerCase() === tag) { stack.length = i; break; }
            }
            continue;
        }
        const el = new El(root.ownerDocument, tag);
        parseAttrs(el, m[3] || "");
        top.appendChild(el);
        if (!m[4] && !VOID.has(tag)) { stack.push(el); }
    }
}

/** A document: <html><body/></html>, listeners on the document, and `fire`
 *  that runs capture listeners on the document first, like the browser. */
export function makeDocument() {
    const doc = {
        listeners: {},
        activeElement: null,
        addEventListener(t, f, capture) { (doc.listeners[t] = doc.listeners[t] || []).push({ f, capture: !!capture }); },
        removeEventListener(t, f) { doc.listeners[t] = (doc.listeners[t] || []).filter((x) => x.f !== f); },
        createElement: (t) => new El(doc, t),
        querySelector: (s) => doc.documentElement.querySelector(s),
        querySelectorAll: (s) => doc.documentElement.querySelectorAll(s),
        getElementById: (id) => doc.documentElement.getElementById(id),
        /** Dispatch a document-level event the way the page would see it. */
        fire(type, target, extra = {}) {
            const ev = Object.assign({
                type, target, defaultPrevented: false, propagationStopped: false, immediateStopped: false,
                preventDefault() { this.defaultPrevented = true; },
                stopPropagation() { this.propagationStopped = true; },
                stopImmediatePropagation() { this.immediateStopped = true; this.propagationStopped = true; },
            }, extra);
            for (const { f, capture } of doc.listeners[type] || []) {
                if (capture && !ev.immediateStopped) { f(ev); }
            }
            // The target's own listeners (bubble), unless stopped.
            for (let n = target; n && !ev.propagationStopped; n = n.parentElement) {
                for (const f of n.listeners[type] || []) { f(ev); }
            }
            return ev;
        },
    };
    doc.documentElement = new El(doc, "html");
    doc.body = new El(doc, "body");
    doc.documentElement.appendChild(doc.body);
    doc.activeElement = doc.body;
    return doc;
}

/** Fake timers: `t.setTimeout` / `t.clearTimeout`, and `advance(ms)`. */
export function fakeTimers() {
    let now = 0;
    let seq = 0;
    const q = new Map();
    return {
        setTimeout(fn, ms) { seq += 1; q.set(seq, { at: now + (ms || 0), fn }); return seq; },
        clearTimeout(id) { q.delete(id); },
        advance(ms) {
            const end = now + ms;
            for (;;) {
                let next = null;
                for (const [id, t] of q) { if (t.at <= end && (!next || t.at < next[1].at)) { next = [id, t]; } }
                if (!next) { break; }
                q.delete(next[0]);
                now = next[1].at;
                next[1].fn();
            }
            now = end;
        },
        get pending() { return q.size; },
    };
}
