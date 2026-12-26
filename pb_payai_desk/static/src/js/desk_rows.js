/** @odoo-module **/
/**
 * PAYAI DESK P3 — the round button (and the amber dot) on a record's row.
 *
 * One watcher for every screen. A row says what it is with `data-desk-model`
 * and `data-desk-id`; anything that carries both gets a button while the Desk
 * is on. Off: every trace is taken out again, and nothing is watched.
 *
 * P7: a page or a drawer about ONE record names itself in its header and says
 * with `data-desk-slot` where the button goes: in the flow, before the last thing
 * there (the X), so it covers nothing. `data-desk-whole` marks the whole page or
 * drawer: the picture is of that. Some drawers open in the overlay container, so
 * that is watched too; in there only a marked drawer counts, never a pop-up list.
 *
 * The buttons are placed out of the flow (desk.scss), so a row keeps its height
 * and its own buttons keep their place. They read their row when pressed, never
 * before: a screen may give the same element to another record.
 */
export const ROWS = "[data-desk-model][data-desk-id]";
export const DRAWER = '[data-desk-whole="drawer"]';
const OVERLAYS = ".o-overlay-container";
const SETTLE_MS = 120;
const BATCH = 80;                   // the most `rpc_spot` takes at once
const DOTS_LAST_MS = 60000;

/** {model: [ids]} of the rows on screen, no repeats, no unsaved row. */
export function rowsByModel(rows) {
    const out = {};
    for (const { model, id } of rows) {
        const list = (out[model] = out[model] || []);
        if (id > 0 && !list.includes(id)) {
            list.push(id);
        }
    }
    return out;
}

/** `list` in pieces the server takes. */
export function batches(list, size = BATCH) {
    const out = [];
    for (let at = 0; at < list.length; at += size) {
        out.push(list.slice(at, at + size));
    }
    return out;
}

/** PayAI's round button floats over the page. How far from the right it must stand
 *  so that it is never in a column of row buttons, however the page is scrolled.
 *  `columns`: [{left, right}] of the row buttons; `right`: its usual place. */
export function clearOf(columns, { view, width, right }, gap = 10) {
    let at = right;
    for (const column of [...columns].sort((a, b) => b.right - a.right)) {
        if (column.left < view - at + gap && column.right > view - at - width - gap) {
            at = Math.ceil(view - column.left + gap);
        }
    }
    return at + width > view ? right : at;
}
const FAB = 52;                     // its size while the Desk is on (desk.scss)

export class DeskRows {
    /** deps: {roots() -> [elements], settled(), asks(model), press(model, id, row), spot(model, ids) -> promise,
     *         words(key), picked() and looking() -> "model:id" | ""} */
    constructor(deps) {
        this.deps = deps;
        this.watcher = null;
        this.roots = [];
        this.timer = 0;
        this.asked = {};            // model -> {at: {id: time}, notes: {id: words}, queue}
        this.tip = null;
        this.scan = this.scan.bind(this);
    }

    get running() {
        return Boolean(this.watcher);
    }

    start() {
        const roots = this.deps.roots().filter(Boolean);
        if (!roots.length || (this.watcher && roots.length === this.roots.length
                && roots.every((root, i) => root === this.roots[i]))) {
            return;
        }
        this.stop();
        this.roots = roots;
        this.watcher = new MutationObserver(() => this.later());
        this.sizes = new ResizeObserver(() => this._clearFab());
        for (const root of roots) {
            this.watcher.observe(root, { childList: true, subtree: true });
        }
        this.sizes.observe(roots[0]);
        this.scan();
    }

    stop() {
        if (this.watcher) {
            this.watcher.disconnect();
            this.watcher = null;
            this.sizes.disconnect();
            this._moveFab("");
        }
        clearTimeout(this.timer);
        this.timer = 0;
        this.asked = {};
        this._hideTip();
        for (const root of this.roots) {
            root.querySelectorAll(".pdesk-spot").forEach((spot) => spot.remove());
            root.querySelectorAll(".pdesk-host").forEach((host) => host.classList.remove("pdesk-host"));
            root.querySelectorAll("[data-desk-picked]").forEach((row) => row.removeAttribute("data-desk-picked"));
        }
        this.roots = [];
    }

    later() {
        if (!this.timer) {
            this.timer = setTimeout(this.scan, SETTLE_MS);
        }
    }

    _rows() {
        const rows = [];
        for (const el of this.roots.flatMap((root) => [...root.querySelectorAll(ROWS)])) {
            if (el.closest(OVERLAYS) && !el.closest(DRAWER)) {
                continue;               // a list in a pop-up is there to pick from
            }
            const model = el.dataset.deskModel;
            const id = Number(el.dataset.deskId) || 0;
            if (id > 0 && this.deps.asks(model)) {
                rows.push({ el, model, id });
            }
        }
        return rows;
    }

    count() {
        return this._rows().length;
    }

    scan() {
        clearTimeout(this.timer);
        this.timer = 0;
        if (!this.watcher) {
            return;
        }
        const rows = this._rows();
        for (const { el } of rows) {
            if (!el.querySelector(".pdesk-spot")) {
                this._place(el);
            }
        }
        if (this.tip && this.tip.owner && !this.tip.owner.isConnected) {
            this._hideTip();
        }
        this.mark(rows);
        this._dots(rows);
        this._clearFab();
        this.deps.settled();
    }

    /** PayAI's own button steps aside, out of the column of the row buttons. */
    _clearFab() {
        if (!this.watcher) {
            return;
        }
        const columns = new Map();
        // A header button is at the top: PayAI's own never comes near it.
        for (const button of this.roots[0].querySelectorAll(".pdesk-spot:not(.pdesk-inline) > .pdesk-btn")) {
            const { left, right } = button.getBoundingClientRect();
            if (right > left) {
                columns.set(Math.round(left), { left, right });
            }
        }
        const view = document.documentElement.clientWidth;
        const usual = view <= 640 ? 14 : 24;
        const at = clearOf([...columns.values()], { view, width: FAB, right: usual });
        this._moveFab(at === usual ? "" : `${at}px`);
    }

    /** Written only when it changes: a style on the page is dear (ledger T14). */
    _moveFab(right) {
        if (right !== (this.fab || "")) {
            this.fab = right;
            document.body.style.setProperty("--pdesk-fab", right || null);
            document.body.classList.toggle("pdesk-aside", Boolean(right));
        }
    }

    _place(row) {
        const slot = row.matches("[data-desk-slot]") ? row : row.querySelector("[data-desk-slot]");
        const host = slot || (row.matches("tr") && row.lastElementChild) || row;
        const spot = document.createElement("span");
        spot.className = slot ? "pdesk-spot pdesk-inline" : "pdesk-spot";
        spot.dataset.payaiDesk = "1";
        // `data-coach`: the lesson "How do I ask PayAI about one record?" points here.
        spot.innerHTML = `<button type="button" class="pdesk-btn" data-coach="desk-row">
            <svg class="lrn-ic" aria-hidden="true"><use href="#lrn-i-crosshair"/></svg></button>`;
        const button = spot.firstElementChild;
        button.setAttribute("aria-label", this.deps.words(slot ? "askRecord" : "askRow"));
        // The row itself opens on a click or Enter: those belong to the button now.
        const mine = (ev) => ev.stopPropagation();
        for (const name of ["mousedown", "pointerdown", "touchstart", "dblclick"]) {
            button.addEventListener(name, mine, { passive: true });
        }
        button.addEventListener("keydown", (ev) => {
            if (ev.key === "Enter" || ev.key === " ") {
                ev.stopPropagation();
            }
        });
        button.addEventListener("click", (ev) => {
            ev.stopPropagation();
            ev.preventDefault();
            this._hideTip();
            this.deps.press(row.dataset.deskModel, Number(row.dataset.deskId),
                (slot && row.closest("[data-desk-whole]")) || row);
        });
        button.addEventListener("mouseenter", () => this._showTip(button));
        button.addEventListener("focus", () => this._showTip(button));
        button.addEventListener("mouseleave", () => this._hideTip());
        button.addEventListener("blur", () => this._hideTip());
        if (slot) {
            slot.insertBefore(spot, slot.lastElementChild);
            return;
        }
        host.classList.add("pdesk-host");
        host.append(spot);
    }

    /** Which row the open case is about, and which one is being read. */
    mark(rows = this._rows()) {
        const picked = this.deps.picked();
        const looking = this.deps.looking();
        for (const { el, model, id } of rows) {
            const key = `${model}:${id}`;
            if ((el.dataset.deskPicked === "1") !== (key === picked)) {
                if (key === picked) {
                    el.dataset.deskPicked = "1";
                } else {
                    delete el.dataset.deskPicked;
                }
            }
            const button = el.querySelector(".pdesk-btn");
            if (button) {
                button.setAttribute("aria-busy", key === looking ? "true" : "false");
            }
        }
    }

    // ------------------------------------------------------------------ the dots
    /** Every row on screen gets its dot. Only rows not asked about in the last
     *  minute are asked about, 80 at a time, one question after the other. */
    _dots(rows) {
        const now = Date.now();
        for (const [model, ids] of Object.entries(rowsByModel(rows))) {
            const seen = (this.asked[model] = this.asked[model] || { at: {}, notes: {}, queue: Promise.resolve() });
            const due = ids.filter((id) => !(now - seen.at[id] < DOTS_LAST_MS));
            due.forEach((id) => { seen.at[id] = now; });
            this._drawDots(model, seen.notes);
            for (const some of batches(due)) {
                seen.queue = seen.queue.then(() => this._askDots(model, seen, some));
            }
        }
    }

    async _askDots(model, seen, ids) {
        if (this.asked[model] !== seen) {
            return;                     // switched off meanwhile
        }
        try {
            const notes = (await this.deps.spot(model, ids)) || {};
            ids.forEach((id) => { seen.notes[id] = notes[id] || ""; });
        } catch {
            return;                     // no dots: the buttons still work
        }
        if (this.asked[model] === seen) {
            this._drawDots(model, seen.notes);
        }
    }

    _drawDots(model, notes) {
        if (!this.watcher) {
            return;
        }
        for (const row of this._rows()) {
            if (row.model !== model) {
                continue;
            }
            const note = String(notes[row.id] || "");
            const spot = row.el.querySelector(".pdesk-spot");
            let dot = spot && spot.querySelector(".pdesk-dot");
            if (!spot || (dot ? dot.title : "") === note) {
                continue;
            }
            if (!note) {
                dot.remove();
                continue;
            }
            if (!dot) {
                dot = document.createElement("span");
                dot.className = "pdesk-dot";
                dot.dataset.payaiDesk = "1";
                dot.setAttribute("role", "img");
                spot.append(dot);
            }
            dot.title = note;
            dot.setAttribute("aria-label", note);
        }
    }

    // ----------------------------------------------------------------- the label
    /* One label for the page, outside the rows: a table cell would cut it off. */
    _showTip(button) {
        this._hideTip();
        const tip = document.createElement("span");
        tip.className = "pdesk-tip";
        tip.dataset.payaiDesk = "1";
        tip.setAttribute("aria-hidden", "true");
        tip.textContent = this.deps.words("askDesk");
        const dot = button.parentElement && button.parentElement.querySelector(".pdesk-dot");
        if (dot) {
            const note = document.createElement("small");
            note.textContent = dot.title;
            tip.append(note);
        }
        document.body.append(tip);
        const at = button.getBoundingClientRect();
        const box = tip.getBoundingClientRect();
        const above = at.top - box.height - 7;
        tip.style.left = `${Math.max(8, Math.min(window.innerWidth - box.width - 8, at.right - box.width))}px`;
        tip.style.top = `${above > 8 ? above : at.bottom + 7}px`;
        this.tip = tip;
        this.tip.owner = button;
    }

    _hideTip() {
        if (this.tip) {
            this.tip.remove();
            this.tip = null;
        }
    }
}
