/** @odoo-module **/
/**
 * PAYAI DESK P3 — the two pictures of a case: the record and the whole screen.
 *
 * ONE drawing of the visible page; the record is cut out of it. Drawing twice
 * would take twice as long and could show two different moments. A picture that
 * fails is left out: it never stops a question.
 *
 * PayAI's card shows a small one (`small`): the start of the row, or of the header of a
 * page or drawer, where the name is. The whole of a wide one would be a grey blur there.
 * No header on screen, one that something covers, or a page on a phone, no small picture. A ticket always gets the whole.
 */
import { loadJS } from "@web/core/assets";
import { DRAWER, ROWS } from "./desk_rows";

const LIB = "/pb_helpdesk/static/lib/html2canvas-pro.min.js";
const MOST_BYTES = 350000;
const MOST_SIDE = 1600;
const TAKE_MS = 8000;
/* The PayAI drawer, the Desk's own buttons and dots, and what the Helpdesk's own
   camera leaves out (desk.js `visiblePage`). */
const LEAVE_OUT = ".lrn-coachhost,.lrn-spot-hole,.payai-floating-pill,.payai-chat-panel,[data-payai-desk],"
    + "dialog,iframe,video,input[type=password],[data-private]";

let library = null;

/** The library writes itself to `window.html2canvas`, where another screen keeps
 *  an older copy: take ours and put theirs back. */
async function camera() {
    if (!library) {
        const had = Object.prototype.hasOwnProperty.call(window, "html2canvas");
        const theirs = window.html2canvas;
        await loadJS(LIB);
        const mine = window.html2canvas;
        if (had) {
            window.html2canvas = theirs;
        } else {
            delete window.html2canvas;
        }
        if (typeof mine !== "function" || mine === theirs) {
            throw new Error("no camera");
        }
        library = mine;
    }
    return library;
}

function sheet(width, height) {
    const canvas = document.createElement("canvas");
    canvas.width = Math.max(1, Math.round(width));
    canvas.height = Math.max(1, Math.round(height));
    return canvas;
}

function isBlank(canvas) {
    const pixels = canvas.getContext("2d").getImageData(0, 0, canvas.width, canvas.height).data;
    let ink = 0;
    for (let n = 0; n < pixels.length && ink < 25; n += 32) {
        if (pixels[n + 3] > 200 && pixels[n] < 160) {
            ink += 1;
        }
    }
    return ink < 25;
}

/** A part of `source` as a JPEG: at most 1,600 px a side and 350 KB. */
async function jpeg(source, box) {
    let scale = Math.min(1, MOST_SIDE / Math.max(box.width, box.height));
    for (let round = 0; round < 4; round++) {
        const canvas = sheet(box.width * scale, box.height * scale);
        const pen = canvas.getContext("2d");
        pen.fillStyle = "#fff";
        pen.fillRect(0, 0, canvas.width, canvas.height);
        pen.drawImage(source, box.x, box.y, box.width, box.height, 0, 0, canvas.width, canvas.height);
        for (const quality of [0.86, 0.72, 0.58, 0.45]) {
            const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", quality));
            if (blob && blob.size <= MOST_BYTES) {
                return blob;
            }
        }
        scale *= 0.75;
    }
    return null;
}

/** The part of `el` that is on screen, in page pixels. */
export function onScreen(rect, width, height) {
    const x = Math.max(0, rect.left);
    const y = Math.max(0, rect.top);
    const box = { x, y, width: Math.min(width, rect.right) - x, height: Math.min(height, rect.bottom) - y };
    return box.width >= 8 && box.height >= 8 ? box : null;
}

const CARD = { width: 460, height: 150, least: 40 };     // the card's own shape, 3 : 1

/** The part of a header that can be read on PayAI's card, or null. */
export function cardBox(rect, width, height, least = CARD.least) {
    const box = onScreen(rect, width, height);
    const wanted = Math.min(rect.bottom - rect.top, CARD.height) * 0.8;
    if (!box || box.height < Math.max(least, wanted) || box.y > rect.top + 1 || box.x > rect.left + 1) {
        return null;                    // scrolled away, or part of it is
    }
    return Object.assign(box, { width: Math.min(box.width, CARD.width), height: Math.min(box.height, CARD.height) });
}

/* The library works on a copy of the page and, for every element that moves,
   writes to that element. This product has some 900 `:has()` rules, and with them
   ONE such write costs the browser over 100 ms: the page stood still for a minute
   and more. Nothing moves in the copy, so nothing is written. (Shadows: the library
   smudges them into grey bands.) */
const HOLD_STILL = "*,*::before,*::after{animation:none!important;transition:none!important;box-shadow:none!important}";

const SCROLLER = ".o_action_manager";

/** The page keeps room at its end for PayAI's round button. That button is left out of
 *  the copy, and its room with it, so a list at its end slid down: the picture of one
 *  person then showed somebody else. Give the room back. */
function keepPlace(copy) {
    const real = document.querySelector(SCROLLER);
    const same = copy.querySelector(SCROLLER);
    const missing = real && same ? real.scrollTop - same.scrollTop : 0;
    if (missing > 0) {
        const room = parseFloat(copy.defaultView.getComputedStyle(same).paddingBottom) || 0;
        same.style.setProperty("padding-bottom", `${Math.ceil(room + missing + 1)}px`, "important");
        same.scrollTop = real.scrollTop;
    }
}

/** The PRESSED record ("model:id") in the copy: the same place among those with its mark,
 *  and still that record, on the page and in the copy: a screen may give the same element
 *  to another record meanwhile. Else null: no picture is better than the wrong person. */
export function twin(el, page, copy, pressed) {
    const mark = el.matches("[data-desk-whole]") ? "[data-desk-whole]" : ROWS;
    const found = [...copy.querySelectorAll(mark)][[...page.querySelectorAll(mark)].indexOf(el)];
    const name = (node) => {
        const own = node && (node.matches(ROWS) ? node : node.querySelector(ROWS));
        return own ? `${own.dataset.deskModel}:${own.dataset.deskId}` : "";
    };
    return pressed && name(el) === pressed && name(found) === pressed ? found : null;
}

/** Does something else lie over this part of `node`, such as a search bar that stays in
 *  place? The name could be under it. Asked of the copy, where PayAI itself is not. */
export function covered(page, node, box) {
    return [0.05, 0.35, 0.65].some((x) => [0.15, 0.5, 0.85].some((y) => {
        const top = page.elementFromPoint(box.x + box.width * x, box.y + box.height * y);
        return Boolean(top) && !node.contains(top) && !top.contains(node);
    }));
}

/** Get the copy ready: still, and with the sprite's icons drawn in (an icon that
 *  only points at the sprite is an empty square in a picture). */
function prepare(copy) {
    const style = copy.createElement("style");
    style.textContent = HOLD_STILL;
    copy.head.append(style);
    for (const use of copy.querySelectorAll("svg > use")) {
        const symbol = document.getElementById(String(use.getAttribute("href") || "").slice(1));
        if (!symbol || symbol.localName !== "symbol") {
            continue;
        }
        const svg = use.parentNode;
        const seen = copy.defaultView.getComputedStyle(svg);
        for (const name of ["fill", "stroke", "stroke-width", "stroke-linecap", "stroke-linejoin"]) {
            svg.setAttribute(name, seen.getPropertyValue(name));
        }
        svg.setAttribute("viewBox", symbol.getAttribute("viewBox") || "0 0 24 24");
        svg.innerHTML = symbol.innerHTML;
    }
    keepPlace(copy);
    liftDrawer(copy);
}

/* An empty box that keeps its names (so the styles still fit) and cuts nothing off. */
const OPEN_BOX = "display:block!important;position:static!important;overflow:visible!important;height:0!important;"
    + "min-height:0!important;margin:0!important;padding:0!important;border:0!important;background:none!important";

/** In the copy, put an open drawer at the end of the page. The library cuts a drawer
 *  off at the edge of the box that scrolls behind it, which a browser never does:
 *  the top of the drawer, with the name, would be missing. */
function liftDrawer(copy) {
    for (const drawer of copy.querySelectorAll(DRAWER)) {
        const around = [];
        let top = null;
        for (let node = drawer; node && node !== copy.body; node = node.parentElement) {
            around.push(node);
            if (copy.defaultView.getComputedStyle(node).position === "fixed") {
                top = node;
            }
        }
        if (!top) {
            continue;
        }
        const scrolled = [...top.querySelectorAll("*")].filter((node) => node.scrollTop)
            .map((node) => [node, node.scrollTop]);
        let whole = top;
        for (const node of around.slice(around.indexOf(top) + 1)) {
            const box = node.cloneNode(false);
            box.style.cssText = OPEN_BOX;
            box.append(whole);
            whole = box;
        }
        copy.body.append(whole);
        scrolled.forEach(([node, place]) => (node.scrollTop = place));
    }
}

/** Under the edge of the screen, so not in the picture. A drawer is on screen even
 *  when the empty box it was put in stands at the end of a long page. */
function below(node, height) {
    return node.getBoundingClientRect().top > height && !node.querySelector(DRAWER);
}

async function draw(el, pressed) {
    const width = window.innerWidth;
    const height = window.innerHeight;
    const whole = Boolean(el && el.matches("[data-desk-whole]"));
    const phonePage = whole && el.dataset.deskWhole !== "drawer" && width <= 480;
    let row = null;
    let start = null;
    const shoot = await camera();
    const scale = Math.min(window.devicePixelRatio || 1, 2);
    const canvas = await shoot(document.body, {
        backgroundColor: "#ffffff", logging: false, allowTaint: false, useCORS: false,
        width, height, x: window.scrollX, y: window.scrollY, scale,
        ignoreElements: (node) => node.matches(LEAVE_OUT) || below(node, height),
        onclone: (copy) => {
            const same = el && el.isConnected ? twin(el, document, copy, pressed) : null;
            prepare(copy);
            // Measured where it is DRAWN, never where it was on the page.
            row = same && onScreen(same.getBoundingClientRect(), width, height);
            const head = row && !phonePage && (whole ? same.querySelector(ROWS) : same);
            start = head ? cardBox(head.getBoundingClientRect(), width, height, whole ? CARD.least : 8) : null;
            if (start && covered(copy, head, start)) {
                start = null;
            }
        },
    });
    if (isBlank(canvas)) {
        return [];
    }
    const zoom = canvas.width / width;
    const inCanvas = (box) => box && { x: box.x * zoom, y: box.y * zoom, width: box.width * zoom, height: box.height * zoom };
    const cut = inCanvas(row);
    const out = [];
    for (const [key, box] of [["picRecord", cut], ["picScreen", { x: 0, y: 0, width: canvas.width, height: canvas.height }]]) {
        const blob = box ? await jpeg(canvas, box).catch(() => null) : null;
        if (blob) {
            out.push({ key, blob });
        }
    }
    const record = out.find((picture) => picture.key === "picRecord");
    if (record) {
        record.small = start && await jpeg(canvas, inCanvas(start)).catch(() => null);
    }
    return out;
}

/** [{key, blob, small}] — up to two; never throws, never waits longer than 8 seconds.
 *  `el` is the row that was pressed and `model`, `resId` the record it was pressed for. */
export async function takePictures(el, model, resId) {
    try {
        return await Promise.race([
            draw(el, `${model}:${resId}`),
            new Promise((resolve) => setTimeout(() => resolve([]), TAKE_MS)),
        ]);
    } catch (error) {
        console.warn("PayAI Desk: no picture this time", error);
        return [];
    }
}
