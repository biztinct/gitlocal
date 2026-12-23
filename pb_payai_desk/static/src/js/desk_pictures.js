/** @odoo-module **/
/**
 * PAYAI DESK P3 — the two pictures of a case: the record and the whole screen.
 *
 * ONE drawing of the visible page; the record is cut out of it. Drawing twice
 * would take twice as long and could show two different moments. A picture that
 * fails is left out: it never stops a question.
 */
import { loadJS } from "@web/core/assets";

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

/* The library works on a copy of the page and, for every element that moves,
   writes to that element. This product has some 900 `:has()` rules, and with them
   ONE such write costs the browser over 100 ms: the page stood still for a minute
   and more. Nothing moves in the copy, so nothing is written. (Shadows: the library
   smudges them into grey bands.) */
const HOLD_STILL = "*,*::before,*::after{animation:none!important;transition:none!important;box-shadow:none!important}";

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
}

async function draw(el) {
    const width = window.innerWidth;
    const height = window.innerHeight;
    const row = el && el.isConnected ? onScreen(el.getBoundingClientRect(), width, height) : null;
    const shoot = await camera();
    const scale = Math.min(window.devicePixelRatio || 1, 2);
    const canvas = await shoot(document.body, {
        backgroundColor: "#ffffff", logging: false, allowTaint: false, useCORS: false,
        width, height, x: window.scrollX, y: window.scrollY, scale,
        ignoreElements: (node) => node.matches(LEAVE_OUT) || node.getBoundingClientRect().top > height,
        onclone: prepare,
    });
    if (isBlank(canvas)) {
        return [];
    }
    const zoom = canvas.width / width;
    const cut = row && { x: row.x * zoom, y: row.y * zoom, width: row.width * zoom, height: row.height * zoom };
    const out = [];
    for (const [key, box] of [["picRecord", cut], ["picScreen", { x: 0, y: 0, width: canvas.width, height: canvas.height }]]) {
        const blob = box ? await jpeg(canvas, box).catch(() => null) : null;
        if (blob) {
            out.push({ key, blob });
        }
    }
    return out;
}

/** [{key, blob}] — up to two; never throws, never waits longer than 8 seconds. */
export async function takePictures(el) {
    try {
        return await Promise.race([
            draw(el),
            new Promise((resolve) => setTimeout(() => resolve([]), TAKE_MS)),
        ]);
    } catch (error) {
        console.warn("PayAI Desk: no picture this time", error);
        return [];
    }
}
