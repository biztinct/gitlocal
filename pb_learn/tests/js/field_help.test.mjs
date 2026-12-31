/**
 * PLAINWORDS P1 — field help at the label, run in node (T1–T9).
 *
 *   T1  fieldCardHTML: the order (name · plain · example · tabs · actions),
 *       every part absent when it has nothing (no empty box, no empty tab, no
 *       strip for one tab), the note headings, EN + VI, escaping, no "Odoo";
 *   T2  the tabs: only tabs with content, the first open, the arrow keys;
 *   T3  hover intent with fake timers (320 ms open, 80 ms switch, the grace
 *       into the card, leave closes, pinned stays, touch-only and blocked
 *       do nothing) and on the real page wiring;
 *   T4  W2: a click on a header's own words reaches the header; the (i)'s
 *       press does not;
 *   T5  controlFor, and the one line under a box while it is typed in;
 *   T6  "Use the example": offered only with `fill` + an editable box that is
 *       still empty or as drawn; fires input + change;
 *   T7  helpDockMode, the docked panel giving way to PayAI, and a screen
 *       change releasing the pin and "Show all help";
 *   T8  the "?" key and the More menu item;
 *   T9  placement: under the control, never under docked PayAI, inside a
 *       390 px screen.
 *
 * Run: node pb_learn/tests/js/field_help.test.mjs   (exit 1 on failure)
 */
import fs from "node:fs";
import path from "node:path";
import { check, load, summary, ROOT } from "./harness.mjs";
import { makeDocument, fakeTimers } from "./mini_dom.mjs";

const pb = globalThis.__pb;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// ---- the browser this runs in
const doc = makeDocument();
globalThis.document = doc;
let HOVERLESS = false;
const winListeners = {};
globalThis.window = {
    innerWidth: 1440, innerHeight: 900,
    matchMedia: (q) => ({ matches: q === "(hover: none)" ? HOVERLESS : false }),
    addEventListener: (t, f) => { (winListeners[t] = winListeners[t] || []).push(f); },
    removeEventListener: () => {},
    localStorage: { getItem: () => null, setItem: () => {} },
};

const CONTENT = JSON.parse(fs.readFileSync(
    path.join(ROOT, "pb_learn", "static", "content", "learn_content.json"), "utf-8"));
const runtime = await load("@pb_learn/engine/runtime");
const panel = await load("@pb_learn/coach/guide_panel", ["@pb_learn/engine/runtime"]);
const info = await load("@pb_learn/coach/field_info",
                        ["@pb_learn/engine/runtime", "@pb_learn/engine/glossary", "@pb_learn/coach/guide_panel"]);
const { RT } = runtime;
RT.chrome = CONTENT.chrome;
RT.lang = "en";
const T = (k) => runtime.T(k);
const E = (k) => runtime.esc(T(k));
const at = (html, needle) => String(html).indexOf(needle);
const count = (html, re) => (String(html).match(re) || []).length;

// The card the sample content makes (Run payroll › From), and a full card.
const FROM = {
    key: "date_from", column: "From", columns: ["From", "Từ"], anchor: "pw-scope", derived: false,
    field: "date_start", type: "date", label: "Start date", help: "",
    plain: "The first day you are paying staff for.\n\nSome companies count the month differently.",
    example: "You are paying December. From is 1 December 2026.",
    example_short: "1 Dec 2026, the first day you are paying for.",
    note: "Check this date before the pay is worked out.", note_kind: "mistake",
    fill: "2026-12-01",
    choices: [], filled_by: "The first day of the month, or of the scheme's own cycle.", source_values: [],
    used_by: [{ label: "The days every payslip in the run covers" }, { label: "The period on the Runs board" }],
    if_changed: "Changes which days the payslips cover.",
};
const STAGE = {
    key: "stage", column: "Where it is", derived: true, anchor: "pk-steps",
    values: [{ value: "draft", label: "Draft", when: "You are still working on it." },
             { value: "done", label: "Done", when: "" }],
    filled_by: "A run is a draft once it is computed.", used_by: [], if_changed: "",
    plain: "A pay run is the job of paying one group of staff for one month.",
    example: "You get the December pay ready on the 26th.",
    note: "You cannot change this label yourself.", note_kind: "know",
};

// =================================================================== T1
function t1() {
    console.log("T1 the card: order and absence");
    const outsideAction = { contains: () => false };
    const productDrawer = { matches: () => true };
    check(info.affectsFieldSurface({ target: {}, addedNodes: [productDrawer], removedNodes: [] }, outsideAction),
          "showing a product drawer outside the action refreshes the fields");
    check(!info.affectsFieldSurface({ target: {}, addedNodes: [], removedNodes: [] }, outsideAction),
          "unrelated body changes leave the fields alone");
    const status = { column: "Not sent yet", use_heading: true };
    check(info.fieldTitle(status, { textContent: " Đã gửi " }) === "Đã gửi", "a repeated status uses the words on this row");
    check(info.fieldTitle(status, null) === "Not sent yet", "a field without a visible heading uses its column");
    check(info.fieldTitle(FROM, { textContent: "December" }) === "From", "a regular field keeps its authored heading");
    const html = panel.fieldCardHTML(FROM, { floating: true, watch: true, canFill: true });
    const order = [at(html, 'class="lrn-fc-name"'), at(html, 'class="lrn-fc-plain"'), at(html, 'class="lrn-fc-eg"'),
                   at(html, 'role="tablist"'), at(html, 'class="lrn-fc-foot"')];
    check(order.every((v) => v >= 0) && order.every((v, i) => !i || v > order[i - 1]),
          "name · plain · example · tabs · actions, in that order", order.join(","));
    check(count(html, /class="lrn-fc-p"/g) === 2, "plain: two paragraphs split on the blank line");
    check(html.includes(E("fhExample")) && html.includes("You are paying December"), "the amber Example box with its text");
    check(html.includes('data-fc="pin"') && html.includes('data-fc="close"') && html.includes('aria-pressed="false"'),
          "floating: Keep open (aria-pressed) and Close in the head");
    const foot = html.slice(at(html, 'class="lrn-fc-foot"'));
    const acts = Array.from(foot.matchAll(/data-fc="([a-z]+)"/g), (m) => m[1]);
    check(JSON.stringify(acts) === JSON.stringify(["fill", "watch", "guide", "up", "down"]),
          "actions: Use the example · Show me · Ask PayAI · thumbs", acts.join(","));
    check(foot.includes(E("fhUseExample")) && foot.includes(E("fhShowMe")) && foot.includes(E("fhAskPayai")),
          "… worded Use the example / Show me / Ask PayAI");
    // The same renderer in the PayAI Fields row: no pin, no close, no Ask PayAI.
    const row = panel.fieldCardHTML(FROM, { watch: true, idp: "lrngf" });
    check(!row.includes('data-fc="pin"') && !row.includes('data-fc="close"') && !row.includes('data-fc="guide"'),
          "the Fields row: no Keep open, no Close, no Ask PayAI");
    check(row.includes("lrngf-date_from-") && !row.includes("lrnfc-"), "… its tab ids carry their own prefix");
    // No plain words: today's lead.
    const bare = Object.assign({}, FROM, { plain: "", help: "The field's own help.", example: "" });
    const bh = panel.fieldCardHTML(bare, {});
    check(bh.includes('<p class="lrn-fc-help">The field&#39;s own help.</p>') || bh.includes('<p class="lrn-fc-help">The field\'s own help.</p>'),
          "no plain: the field's own help leads, as today");
    check(!bh.includes("lrn-fc-plain") && !bh.includes("lrn-fc-eg"), "… and no example box when there is no example");
    const dbare = Object.assign({}, STAGE, { plain: "" });
    check(panel.fieldCardHTML(dbare, {}).includes(`<p class="lrn-fc-help">${runtime.esc(STAGE.filled_by)}</p>`),
          "no plain on a worked-out field: how it is worked out leads");
    check(!panel.fieldTabs(dbare).some((t) => t.key === "where"),
          "… and is then not said twice under Where it comes from");
    check(!panel.fieldTabs({...STAGE, plain: STAGE.filled_by, source_values: []}).some(t => t.key === "where"),
          "an identical explanation appears only once");
    // One tab's worth: no strip.
    const one = { key: "x", column: "Lonely", plain: "Words.", note: "Only a note.", note_kind: "do" };
    const oh = panel.fieldCardHTML(one, {});
    check(!oh.includes('role="tablist"') && oh.includes('class="lrn-fc-one"') && oh.includes(E("fhDo")),
          "one tab's worth: its heading, no tab strip");
    // Nothing at all but the name: never an empty box.
    const empty = panel.fieldCardHTML({ key: "e", column: "Empty" }, {});
    check(!/lrn-fc-(plain|eg|tabs|pane|one|help)/.test(empty) && empty.includes("lrn-fc-foot"),
          "a card with nothing to say: no empty box, no empty tab");
    // Note kinds.
    for (const [kind, key] of [["mistake", "fhMistake"], ["know", "fhKnow"], ["do", "fhDo"], ["weird", "fhKnow"]]) {
        const h = panel.fieldCardHTML(Object.assign({}, one, { note_kind: kind }), {});
        check(h.includes(E(key)), `note_kind ${kind} → "${T(key)}"`);
    }
    check(panel.fieldCardHTML(FROM, {}).includes("lrn-fc-note k-mistake") && panel.fieldCardHTML(FROM, {}).includes("alert-triangle"),
          "a common mistake carries the warning icon");
    // Use the example needs both the option and a fill value.
    check(!panel.fieldCardHTML(Object.assign({}, FROM, { fill: "" }), { canFill: true }).includes('data-fc="fill"'),
          "no fill value: no Use the example");
    check(!panel.fieldCardHTML(FROM, {}).includes('data-fc="fill"'), "not fillable here: no Use the example");
    check(panel.fieldCardHTML(FROM, { show: true }).includes('data-fc="show"')
          && !panel.fieldCardHTML(FROM, {}).includes('data-fc="show"'),
          "Show me without a walkthrough only when the field is on the page");
    const nav = panel.fieldCardHTML(FROM, { floating: true, nav: { prev: false, next: true } });
    check(nav.includes(E("fhPrev")) && nav.includes(E("fhNext")) && /data-fc="prev"[^>]*disabled/.test(nav),
          "docked: Previous field (off at the first) and Next field");
    // Escaping.
    const evil = { key: "k\"", column: "<b>x</b>", plain: "<script>alert(1)</script>", example: "a & b < c",
                   note: "\"quoted\"", note_kind: "know",
                   choices: [{ value: "v", label: "<i>l</i>", when: "<u>w</u>" }], derived: false };
    const eh = panel.fieldCardHTML(evil, { floating: true });
    check(!eh.includes("<script>") && !eh.includes("<u>") && !eh.includes("<i>l") && eh.includes("&lt;script&gt;")
          && eh.includes("a &amp; b &lt; c"), "plain, example, choices and the name are escaped");
    check(!/data-key="k"[^"]/.test(eh), "… attributes too");
    // EN + VI.
    RT.lang = "vi";
    const vh = panel.fieldCardHTML(FROM, { floating: true, canFill: true, watch: true });
    for (const vi of ["Ví dụ", "Lỗi hay gặp", "Dùng ví dụ này", "Chỉ cho tôi", "Hỏi PayAI", "Giữ mở", "Nó ảnh hưởng đến gì", "Lấy từ đâu"]) {
        check(vh.includes(vi), `Vietnamese: ${vi}`);
    }
    RT.lang = "en";
    // White-label: none of the new chrome says the brand word.
    const keys = Object.keys(CONTENT.chrome).filter((k) => k.startsWith("fh"));
    // P1b adds two (fhHint, fhGotIt: the one-time hint).
    check(keys.length === 19 && keys.every((k) => CONTENT.chrome[k].en.trim() && CONTENT.chrome[k].vi.trim()
          && CONTENT.chrome[k].en !== CONTENT.chrome[k].vi), "the 19 field-help words (P1 17 + P1b 2): EN and VI, both written", keys.length);
    check(!/odoo/i.test(keys.map((k) => `${CONTENT.chrome[k].en} ${CONTENT.chrome[k].vi}`).join(" ") + html + vh),
          "no brand word in a card or a new word");
}

// =================================================================== T2
function t2() {
    console.log("T2 the tabs");
    const tabs = panel.fieldTabs(FROM);
    check(JSON.stringify(tabs.map((t) => t.key)) === JSON.stringify(["changes", "where", "note"]),
          "From: What it changes · Where it comes from · Common mistake (no Choices)", tabs.map((t) => t.key).join(","));
    check(JSON.stringify(panel.fieldTabs(STAGE).map((t) => t.key)) === JSON.stringify(["choices", "where", "note"]),
          "Where it is: Choices (its values, each with its meaning) first");
    const sh = panel.fieldCardHTML(STAGE, {});
    check(sh.includes("<b>Draft</b><span>You are still working on it.</span>") && sh.includes("<b>Done</b></li>"),
          "a value with a meaning shows it; a value without one is just its name");
    const host = doc.createElement("div");
    doc.body.appendChild(host);
    host.innerHTML = panel.fieldCardHTML(FROM, { floating: true });
    const strip = host.querySelector(".lrn-fc-tabs");
    const tabEls = strip.querySelectorAll("[data-fctab]");
    const panes = host.querySelectorAll(":scope > [data-fcpane]");
    check(tabEls.length === 3 && panes.length === 3, "three tabs, three panes");
    check(tabEls[0].getAttribute("aria-selected") === "true" && !panes[0].hidden && panes[1].hidden && panes[2].hidden,
          "the first is open, the others hidden");
    check(tabEls[1].getAttribute("tabindex") === "-1", "… roving tabindex");
    info.tabKey(tabEls[0], "ArrowRight");
    check(tabEls[1].classList.contains("on") && !panes[1].hidden && panes[0].hidden
          && doc.activeElement === tabEls[1], "→ opens and focuses the next tab");
    info.tabKey(tabEls[1], "End");
    check(!panes[2].hidden && tabEls[2].getAttribute("aria-selected") === "true", "End: the last");
    info.tabKey(tabEls[2], "ArrowRight");
    check(!panes[0].hidden, "→ on the last wraps to the first");
    info.tabKey(tabEls[0], "ArrowLeft");
    check(!panes[2].hidden, "← on the first wraps to the last");
    check(info.tabKey(tabEls[0], "a") === null, "another key does nothing");
    // A press on a tab, through the document's click listener.
    info.installFieldHelp();
    const ev = doc.fire("click", tabEls[1]);
    check(!panes[1].hidden && ev.defaultPrevented, "a press on a tab opens it");
    const kev = doc.fire("keydown", tabEls[1], { key: "ArrowRight" });
    check(!panes[2].hidden && kev.defaultPrevented && !kev.propagationStopped,
          "the arrow keys on a tab move it and swallow nothing else (test_06's rule)");
    host.remove();
}

// =================================================================== the page
/** Run payroll's first step, Pay runs' card and a board with a sortable
 *  header — the shapes the three sample screens really have. */
function page() {
    doc.body.innerHTML = `
      <div class="o_action_manager">
        <div data-coach="pw-scope">
          <label>Batch name</label><input class="pw-in" id="bn"/>
          <div class="pw-row2"><div><label>From</label><input type="date" class="pw-in" id="df"/></div>
          <div><label>To</label><input type="date" class="pw-in" id="dt"/></div></div>
          <label for="dsel">Kind</label><div><select id="dsel"><option value="a">A</option></select></div>
        </div>
        <h4>What should these values do?</h4>
        <div role="radiogroup" data-coach="pw-paymode"><div role="radio" tabindex="0" id="r1">Update</div></div>
        <div data-coach="pk-card"><span class="pbr-lbl">Net pay</span><b>37,000,000</b></div>
        <table data-coach="tr-table"><tr><th id="th1">Component</th><th id="th2">Gross</th></tr></table>
      </div>`;
    const $ = (id) => doc.getElementById(id);
    $("df").value = "2026-12-01";
    $("dt").value = "2026-12-31";
    $("bn").value = "Vietnam office staff · December 2026";
    return $;
}

const FIELDS = [
    Object.assign({}, FROM, { key: "batch_name", column: "Batch name", columns: ["Batch name", "Tên đợt"], fill: "", example_short: "The name the system writes.",
                              note_kind: "know", plain: "The name.", example: "Name eg." }),
    FROM,
    Object.assign({}, FROM, { key: "date_to", column: "To", columns: ["To", "Đến"], fill: "2026-12-31", example_short: "31 Dec 2026." }),
    { key: "pay_data_mode", column: "What should these values do?", anchor: "pw-paymode", derived: true,
      values: [], plain: "Remember or not.", example: "An's wage.", example_short: "Update for a rise." },
    { key: "net", column: "Net pay", anchor: "pk-card", derived: false, help: "", filled_by: "Added up.",
      plain: "The money staff really receive.", example: "37,000,000 ₫.", note: "Fix the payslip.", note_kind: "mistake",
      used_by: [{ label: "Home" }], if_changed: "Read-only." },
    { key: "gross", column: "Gross", anchor: "tr-table", derived: false, plain: "Before anything is taken out.",
      example: "16,000,000 ₫." },
];
let opened = [];
let BLOCKED = false;
let layer = null;

function startLayer() {
    info._resetForTest();
    doc.body.classList.remove("lrn-docked", "lrn-help-docked", "lrn-help-all");
    opened = [];
    const card = (k) => FIELDS.find((f) => f.key === k);
    layer = new info.InfoLayer(doc, () => FIELDS, (key, btn, how) => {
        opened.push([key, (how && how.via) || "click"]);
        info.openFieldCard(btn, card(key), { via: (how && how.via) || "click", onAction: () => {} });
    }, { blocked: () => BLOCKED });
    layer.start();
    return layer;
}

// =================================================================== T3
async function t3() {
    console.log("T3 hover intent");
    const clock = fakeTimers();
    const st = { open: false, key: "", via: "", pinned: false };
    const log = [];
    let canHover = true;
    let blocked = false;
    const hi = new info.HoverIntent({
        open: (k) => { log.push(`open ${k}`); Object.assign(st, { open: true, key: k, via: "hover" }); },
        close: () => { log.push("close"); Object.assign(st, { open: false, key: "" }); },
        state: () => st, blocked: () => blocked, canHover: () => canHover,
        setTimeout: clock.setTimeout, clearTimeout: clock.clearTimeout,
    });
    const $ = page();
    const hA = doc.createElement("label"); hA.className = "lrn-fhl"; hA.setAttribute("data-lrn-fhl", "a");
    const hB = doc.createElement("label"); hB.className = "lrn-fhl"; hB.setAttribute("data-lrn-fhl", "b");
    const card = doc.createElement("div"); card.className = "lrn-fieldcard";
    const inner = doc.createElement("p"); card.appendChild(inner);
    for (const el of [hA, hB, card]) { doc.body.appendChild(el); }
    hi.over(hA);
    clock.advance(319);
    check(!log.length, "resting 319 ms: nothing yet");
    clock.advance(1);
    check(log[0] === "open a", "at 320 ms the card opens", log.join("|"));
    hi.out(hA, hB);
    hi.over(hB);
    clock.advance(79);
    check(log.length === 1, "another label with a card open: not yet at 79 ms");
    clock.advance(1);
    check(log[1] === "open b" && clock.pending === 0, "… switched at 80 ms (and the close it scheduled was cancelled)", log.join("|"));
    hi.out(hB, inner);
    clock.advance(400);
    check(log.length === 2, "moving from the label into the card keeps it open");
    hi.out(inner, doc.body);
    clock.advance(100);
    hi.over(inner);
    clock.advance(400);
    check(log.length === 2, "leaving and coming back inside the 160 ms grace keeps it open");
    hi.out(card, doc.body);
    clock.advance(159);
    check(log.length === 2, "left both: not closed at 159 ms");
    clock.advance(1);
    check(log[2] === "close", "… closed at 160 ms", log.join("|"));
    st.open = true; st.key = "a"; st.via = "hover"; st.pinned = true;
    hi.out(hA, doc.body);
    clock.advance(1000);
    check(log.length === 3, "pinned: leaving never closes it");
    hi.over(hB);
    clock.advance(80);
    check(log[3] === "open b", "pinned: the card follows the pointer to another label (80 ms)");
    st.pinned = false; st.open = true; st.via = "click";
    hi.over(hA);
    clock.advance(400);
    check(log.length === 4, "hovering elsewhere cannot replace a clicked explanation");
    hi.out(hB, doc.body);
    clock.advance(1000);
    check(log.length === 4, "a card opened by a click is not closed by the pointer leaving");
    Object.assign(st, { open: false, key: "", via: "", pinned: false });
    canHover = false;
    hi.over(hA);
    clock.advance(1000);
    check(log.length === 4, "touch-only screen: no hover at all");
    canHover = true;
    blocked = true;
    hi.over(hA);
    clock.advance(1000);
    check(log.length === 4, "a lesson, a walkthrough or the glossary card in front: hover does nothing");
    blocked = false;
    hi.over(hA);
    clock.advance(100);
    blocked = true;
    clock.advance(400);
    check(log.length === 4, "… and a lesson that arrives while waiting stops the open");
    blocked = false;
    hi.over(hA);
    hi.out(hA, doc.body);
    clock.advance(1000);
    check(log.length === 4, "passing over a label without resting opens nothing");

    // The real wiring: the delegated listeners on the document.
    console.log("T3 hover on the page (real listeners, real timers)");
    page();
    startLayer();
    const net = doc.querySelector('[data-lrn-fhl="net"]');
    check(net && net.classList.contains("lrn-fhl") && net.querySelector(".lrn-i"), "the header is marked and keeps its (i)");
    const iBtn = net.querySelector(".lrn-i");
    doc.fire("mousemove", net);
    await sleep(360);
    check(!info.fieldCardOpen(), "the header text and row do nothing when an icon exists");
    doc.fire("mousemove", iBtn);
    doc.fire("mouseout", iBtn, { relatedTarget: net });
    await sleep(360);
    check(!info.fieldCardOpen(), "leaving the icon for its own label cancels a pending preview");
    doc.activeElement = doc.body;
    doc.fire("mousemove", iBtn);
    doc.fire("mouseover", iBtn);
    await sleep(360);
    check(info.fieldCardOpen() && info.cardState().key === "net" && info.cardState().via === "hover"
          && opened[0][1] === "hover", "resting on Net pay opens its card", JSON.stringify(opened));
    check(doc.activeElement === doc.body, "hover never moves focus");
    check(net.classList.contains("lrn-fhl-on"), "the label of the open card is highlighted");
    const cardEl = doc.querySelector(".lrn-fieldcard");
    check(cardEl.innerHTML.includes("The money staff really receive.") && cardEl.innerHTML.includes(E("fhExample")),
          "… with its meaning and its example");
    doc.fire("mouseout", iBtn, { relatedTarget: cardEl });
    await sleep(360);
    check(info.fieldCardOpen(), "into the card: still open");
    doc.fire("mouseout", cardEl, { relatedTarget: doc.body });
    await sleep(360);
    check(!info.fieldCardOpen() && !net.classList.contains("lrn-fhl-on"), "left both: closed, the highlight gone");
    BLOCKED = true;
    doc.fire("mousemove", iBtn);
    doc.fire("mouseover", iBtn);
    await sleep(360);
    check(!info.fieldCardOpen(), "a lesson in front: hover does not open");
    BLOCKED = false;
    await sleep(300);
    doc.fire("mouseover", iBtn);
    await sleep(360);
    check(!info.fieldCardOpen(), "a label sliding under a still pointer (no mousemove) opens nothing (walk W4)");
    doc.fire("mouseout", iBtn, { relatedTarget: doc.body });
    await sleep(300);
    doc.fire("mouseover", iBtn);
    doc.fire("mousemove", iBtn);
    await sleep(360);
    check(info.fieldCardOpen() && info.cardState().key === "net",
          "a one-step arrival (mouseover, then the move that made it) still opens");
    info.closeFieldCard(false);
    BLOCKED = true;
    BLOCKED = false;
    HOVERLESS = true;
    doc.fire("mousemove", iBtn);
    doc.fire("mouseover", iBtn);
    await sleep(360);
    check(!info.fieldCardOpen(), "touch-only: no hover logic");
    doc.fire("mouseout", iBtn, { relatedTarget: net });
    HOVERLESS = false;
    // Click on the (i) of a hover-opened card keeps it open (and toggles after).
    doc.fire("mousemove", iBtn);
    doc.fire("mouseover", iBtn);
    await sleep(360);
    doc.fire("click", iBtn);
    check(info.fieldCardOpen() && info.cardState().via === "click", "a click on the (i) of a card the pointer opened keeps it open");
    doc.fire("mouseout", iBtn, { relatedTarget: doc.body });
    await sleep(360);
    check(info.fieldCardOpen(), "… and the pointer leaving no longer closes it");
    doc.fire("click", iBtn);
    check(!info.fieldCardOpen(), "a second click closes it (toggle, as today)");
    layer.stop();
}

// =================================================================== T4
function t4() {
    console.log("T4 a click on the header's words still reaches the header (W2)");
    page();
    startLayer();
    const th = doc.getElementById("th2");
    let sorted = 0;
    th.addEventListener("click", () => { sorted += 1; });
    const ev = doc.fire("click", th);
    check(sorted === 1 && !ev.defaultPrevented && !ev.propagationStopped, "a press on 'Gross' sorts the column as before");
    const iBtn = th.querySelector(".lrn-i");
    const ev2 = doc.fire("click", iBtn);
    check(sorted === 1 && ev2.propagationStopped && ev2.defaultPrevented && info.fieldCardOpen(),
          "a press on its (i) opens the card and never reaches the header");
    const ev3 = doc.fire("click", doc.getElementById("th1"));
    check(!ev3.defaultPrevented && !info.fieldCardOpen(), "a press elsewhere closes the card and is not swallowed");
    layer.stop();

    // A label forwards clicks on non-interactive descendants to its first
    // labelable control. Model that default action for the Time Off picker.
    doc.body.innerHTML = '<div class="o_action_manager"><div class="pbto-modal wide"><label class="emp-pick"><span>Employee</span>'
        + '<input role="combobox"><div role="listbox"><div role="option">Lan Nguyen</div></div></label></div></div>';
    let opened = 0;
    info.injectInfo(doc, [{ key: "employee", column: "Employee", target: ":root .pbto-modal.wide .emp-pick > span" }], () => opened++);
    const picker = doc.querySelector(".emp-pick");
    const icon = picker.querySelector(".lrn-i");
    const control = picker.querySelector("button, input");
    check(control === picker.querySelector("input"), "Employee still labels the search box when help is available");
    const pick = doc.fire("click", picker.querySelector('[role="option"]'));
    if (!pick.defaultPrevented) doc.fire("click", control);
    check(!pick.defaultPrevented && opened === 0, "selecting an employee leaves help closed");
    check(icon?.getAttribute("role") === "button" && icon.getAttribute("tabindex") === "0",
          "the help icon stays reachable by Tab");
    for (const key of ["Enter", " "]) doc.fire("keydown", icon, { key });
    check(doc.fire("click", icon).defaultPrevented && opened === 3, "Enter, Space and click still open help directly");
}

// =================================================================== T5
async function t5() {
    console.log("T5 the control a label names, and the line under it");
    const $ = page();
    const lab = (txt) => doc.querySelectorAll("label").find((l) => l.textContent.trim().startsWith(txt));
    check(info.controlFor(lab("Batch name")) === $("bn"), "a label with its box right after it");
    check(info.controlFor(lab("From")) === $("df"), "From → its date box");
    check(info.controlFor(lab("Kind")) === $("dsel"), "<label for> → its target");
    const wrap = doc.createElement("label");
    wrap.innerHTML = 'Value type<select id="vt"><option value="x">X</option></select>';
    doc.body.appendChild(wrap);
    check(info.controlFor(wrap) === doc.getElementById("vt"), "a label that wraps its own box");
    check(info.controlFor(doc.getElementById("th1")) === null, "a column header: no control");
    check(info.controlFor(doc.querySelector("span.pbr-lbl")) === null, "a card label: no control");
    const h4 = doc.querySelector("h4");
    check(info.controlFor(h4) === doc.querySelector("[role=radiogroup]"), "a heading over its choices (radiogroup)");
    check(info.findHeader(doc.querySelector('[data-coach="pw-paymode"]'), "What should these values do?") === h4,
          "… and the heading right above an anchor is found as its header");
    wrap.remove();

    startLayer();
    const df = $("df");
    df.focus();
    doc.fire("focusin", df);
    const line = info.egLine();
    check(line && line.previousElementSibling === df && line.classList.contains("lrn-egline"),
          "focus on From: one line right after its box");
    check(line.textContent.includes(`${T("fhExample")}:`) && line.textContent.includes("1 Dec 2026, the first day you are paying for.")
          && line.querySelector("[data-fceg]").textContent === T("fhWhatIsThis"),
          "… the bulb, \"Example: …\" and \"What is this?\"");
    check(doc.querySelectorAll(".lrn-egline").length === 1, "exactly one line on the page");
    const dt = $("dt");
    dt.focus();
    doc.fire("focusout", df);
    doc.fire("focusin", dt);
    check(doc.querySelectorAll(".lrn-egline").length === 1 && info.egLine().previousElementSibling === dt,
          "focus moves to To: the line moves with it (still one)");
    // What is this? → the card, below the box (and the line under it).
    df.rect = { left: 20, top: 200, width: 160, height: 34 };
    dt.rect = { left: 200, top: 200, width: 160, height: 34 };
    info.egLine().rect = { left: 200, top: 238, width: 300, height: 20 };
    lab("To").rect = { left: 200, top: 178, width: 30, height: 18 };
    doc.fire("click", info.egLine().querySelector("[data-fceg]"));
    const cardEl = doc.querySelector(".lrn-fieldcard");
    check(info.fieldCardOpen() && info.cardState().key === "date_to" && info.cardState().via === "line",
          "What is this? opens that field's card");
    check(parseInt(cardEl.style.top, 10) >= 258, "… placed below the box and its line (T9)", cardEl.style.top);
    doc.fire("focusout", dt);
    dt.blur();
    await sleep(5);
    check(info.egLine(), "the line stays while the card opened from it is open");
    info.closeFieldCard(false);
    check(!info.egLine(), "card closed, box not focused: the line goes");
    // A box whose label has help but no one-line example: no line.
    const bn = $("bn");
    FIELDS[0].example_short = "";
    bn.focus();
    doc.fire("focusin", bn);
    check(!info.egLine(), "no example_short: no line (never a cut-down long example)");
    FIELDS[0].example_short = "The name the system writes.";
    bn.blur();
    doc.fire("focusout", bn);
    df.focus();
    doc.fire("focusin", df);
    df.blur();
    doc.fire("focusout", df);
    await sleep(5);
    check(!info.egLine(), "blur: the line is removed");
    // The radiogroup: a radio inside it focused.
    const r1 = doc.getElementById("r1");
    r1.focus();
    doc.fire("focusin", r1);
    check(info.egLine() && info.egLine().previousElementSibling === doc.querySelector("[role=radiogroup]"),
          "a choice inside a radiogroup: the line goes under the group");
    info.removeLine();
    layer.stop();
    check(!doc.querySelector(".lrn-fhl") && !doc.querySelector(".lrn-i"), "the layer stopped: no mark and no (i) left");
}

// A formatted number in a guided form has a wrapper between label and input.
function guidedRegions() {
    page();
    const width = window.innerWidth;
    const wrap = doc.createElement("section");
    wrap.innerHTML = '<h3 class="lrn-fhl" data-help-inline="" data-lrn-fhl="body">The advert</h3><textarea></textarea>'
        + '<div data-help-region=""><b class="lrn-fhl" data-lrn-fhl="stage">Interview</b><small>Meet the team</small></div>'
        + '<div data-help-region=""><b class="lrn-fhl" data-lrn-fhl="channel">Careers page</b><button>Post</button></div>';
    doc.body.appendChild(wrap);
    const open = (key) => info.openFieldCard(wrap.querySelector(`[data-lrn-fhl="${key}"]`),
        {key, column: key, focus_help: true, plain: "DEMO help"}, {via: "kbd"});
    for (const w of [1440, 390]) {
        window.innerWidth = w;
        open("body");
        const card = doc.querySelector(".lrn-fieldcard");
        check(card.classList.contains("lrn-fc-inline") && card.nextElementSibling === wrap.querySelector("textarea"),
            `editor help takes its own space at ${w}`);
        info.closeFieldCard(false);
        check(card.parentElement === doc.body && !card.classList.contains("lrn-fc-inline"), "close restores the floating card");
    }
    for (const key of ["stage", "channel"]) {
        const label = wrap.querySelector(`[data-lrn-fhl="${key}"]`);
        label.rect = {left: 20, top: 105, width: 100, height: 20};
        label.parentElement.rect = {left: 10, top: 100, width: 370, height: 130};
        open(key);
        check(doc.querySelector(".lrn-fieldcard").style.top === "238px", `${key} help clears the entire row at 390`);
        info.closeFieldCard(false);
    }
    window.innerWidth = width;
}

async function guidedField() {
    page();
    const wrap = doc.createElement("label");
    wrap.innerHTML = '<span id="cost-label" class="cost-label">Yearly cost</span><span><input id="cost"/></span>';
    doc.body.appendChild(wrap);
    const options = doc.createElement("div");
    options.innerHTML = '<h3 class="group-label">Format</h3><div role="group"><button>Phone</button></div>'
        + '<h3 class="group-label">Pick a form</h3><div class="pbgs-choices"><button>Short</button></div>';
    doc.body.appendChild(options);
    FIELDS.push({key: "choice", column: "Format", target: ":root .group-label", focus_help: true, plain: "Choose one."});
    FIELDS.push({key: "cost", column: "Yearly cost", target: ":root .cost-label",
        focus_help: true, plain: "Enter the cost for one year.", example: "24,000."});
    startLayer();
    for (const heading of options.querySelectorAll(".group-label")) {
        check(info.controlFor(heading) === heading.nextElementSibling, "help leaves the whole set of choices clear");
    }
    const input = doc.getElementById("cost");
    const label = doc.getElementById("cost-label");
    check(info.controlFor(label) === input, "the card clears the nested number input");
    input.focus();
    doc.fire("focusin", input);
    check(info.cardState().key === "cost" && info.cardState().via === "kbd", "Tab opens the field card");
    info.closeFieldCard(false);
    HOVERLESS = true;
    const event = doc.fire("click", input);
    check(!event.defaultPrevented && !info.fieldCardOpen(), "a tap on the input only edits it");
    HOVERLESS = false;
    info.closeFieldCard(false);
    doc.fire("mouseover", input);
    doc.fire("mousemove", input);
    await sleep(400);
    check(!info.fieldCardOpen(), "resting on a field does not open help");
    layer.stop();
    FIELDS.splice(-2);
}

// =================================================================== T6
function t6() {
    console.log("T6 Use the example");
    const $ = page();
    startLayer();
    const df = $("df");
    check(info.canFill(FROM, df), "From still as the screen drew it + a fill value: offered");
    check(!info.canFill(Object.assign({}, FROM, { fill: "" }), df), "no fill value: not offered");
    df.value = "2026-11-26";
    check(!info.canFill(FROM, df), "the person changed the date: not offered");
    df.value = "";
    check(info.canFill(FROM, df), "an empty box: offered");
    df.disabled = true;
    check(!info.canFill(FROM, df), "a disabled box: not offered");
    df.disabled = false;
    df.readOnly = true;
    check(!info.canFill(FROM, df), "a read-only box: not offered");
    df.readOnly = false;
    const btn = doc.createElement("button");
    btn.setAttribute("aria-haspopup", "dialog");
    check(!info.canFill(Object.assign({}, FROM, { fill: "x" }), btn), "a custom widget (a picker button): not offered");
    const sel = doc.getElementById("dsel");
    check(!info.canFill(Object.assign({}, FROM, { fill: "zz" }), sel) && info.canFill(Object.assign({}, FROM, { fill: "a" }), sel),
          "a select: only a value it has");
    // The card offers it, and the press sets the box through its own events.
    const iBtn = doc.querySelector('[data-lrn-fhl="date_from"] .lrn-i');
    doc.fire("click", iBtn);
    const cardEl = doc.querySelector(".lrn-fieldcard");
    const fill = cardEl.querySelector('[data-fc="fill"]');
    check(!!fill, "the card shows Use the example");
    df.events = [];
    let changed = "";
    df.addEventListener("change", (e) => { changed = e.target.value; });
    doc.fire("click", fill);
    check(df.value === "2026-12-01" && df.events.join(",") === "input,change" && changed === "2026-12-01",
          "the press sets 2026-12-01 and fires input then change (the screen's own code reacts)", df.events.join(","));
    const toast = doc.querySelector(".lrn-fh-toast");
    check(toast && toast.textContent === "Filled in: 2026-12-01" && toast.getAttribute("role") === "status",
          "a toast says \"Filled in: 2026-12-01\"");
    check(!cardEl.querySelector('[data-fc="fill"]') || df.value === "2026-12-01", "after filling, the card is drawn again");
    info.closeFieldCard(false);
    // Batch name: no fill value in the manifest → never offered.
    doc.fire("click", doc.querySelector('[data-lrn-fhl="batch_name"] .lrn-i'));
    check(!doc.querySelector(".lrn-fieldcard").querySelector('[data-fc="fill"]'), "Batch name (no fill): no button");
    info.closeFieldCard(false);
    layer.stop();
}

// =================================================================== T7
function t7() {
    console.log("T7 the pin: dock or float");
    const combos = [];
    for (const pinned of [false, true]) {
        for (const width of [390, 1279, 1280, 1440]) {
            for (const payaiDocked of [false, true]) {
                const want = pinned && width >= 1280 && !payaiDocked ? "dock" : "float";
                combos.push(info.helpDockMode({ width, payaiDocked, pinned }) === want);
            }
        }
    }
    check(combos.length === 16 && combos.every(Boolean), "helpDockMode: all 16 combinations (pinned, width, PayAI docked)");
    const $ = page();
    startLayer();
    window.innerWidth = 1440;
    doc.fire("click", doc.querySelector('[data-lrn-fhl="date_from"] .lrn-i'));
    const cardEl = doc.querySelector(".lrn-fieldcard");
    doc.fire("click", cardEl.querySelector('[data-fc="pin"]'));
    check(info.cardPinned() && cardEl.classList.contains("lrn-fc-docked") && doc.body.classList.contains("lrn-help-docked"),
          "pinned at 1440: docked as a side panel, the page makes room");
    check(cardEl.querySelector('[data-fc="pin"]').getAttribute("aria-pressed") === "true", "… the pin reads pressed");
    const nav = cardEl.querySelector(".lrn-fc-nav");
    check(nav && cardEl.querySelector('[data-fc="prev"]') && cardEl.querySelector('[data-fc="next"]'),
          "docked: Previous field / Next field");
    doc.fire("click", cardEl.querySelector('[data-fc="next"]'));
    check(info.cardState().key === "date_to" && info.cardPinned() && doc.querySelector('[data-lrn-fhl="date_to"]').classList.contains("lrn-fhl-on"),
          "Next field: the To card, still pinned, To highlighted on the page");
    doc.fire("click", doc.getElementById("th1"));
    check(info.fieldCardOpen(), "pinned: an outside click does not close it");
    // Focus follows.
    const bn = $("bn");
    bn.focus();
    doc.fire("focusin", bn);
    check(info.cardState().key === "batch_name", "pinned: focus on Batch name swaps the card to Batch name");
    // PayAI docks: help gives way.
    doc.body.classList.add("lrn-docked");
    info.syncHelpDock();
    check(info.cardPinned() && !cardEl.classList.contains("lrn-fc-docked") && !doc.body.classList.contains("lrn-help-docked"),
          "PayAI docks: the help panel becomes a floating pinned card");
    doc.body.classList.remove("lrn-docked");
    info.syncHelpDock();
    check(cardEl.classList.contains("lrn-fc-docked"), "PayAI leaves the side: the pinned help docks again");
    window.innerWidth = 1200;
    info.syncHelpDock();
    check(!cardEl.classList.contains("lrn-fc-docked") && info.cardPinned(), "under 1280 px: a floating pinned card only");
    window.innerWidth = 1440;
    const esc = doc.fire("keydown", doc.body, { key: "Escape" });
    check(!info.fieldCardOpen() && !info.cardPinned() && esc.immediateStopped, "Escape releases the pin and closes, first rung");
    // The pin pressed again releases it.
    doc.fire("click", doc.querySelector('[data-lrn-fhl="date_from"] .lrn-i'));
    doc.fire("click", cardEl.querySelector('[data-fc="pin"]'));
    doc.fire("click", cardEl.querySelector('[data-fc="pin"]'));
    check(info.fieldCardOpen() && !info.cardPinned() && !cardEl.classList.contains("lrn-fc-docked"),
          "the pin again: released, the card floats");
    info.closeFieldCard(false);
    layer.stop();
}

async function t7b() {
    console.log("T7/T8 the drawer: a screen change, the ? key, the More menu");
    pb.services.orm = { call: async () => null };
    pb.services.action = { currentController: null, doAction: async () => {} };
    pb.services["learn.scenario"] = { state: {}, load: async () => {}, forScreen: () => [], steps: () => [], get: () => null };
    const coachMod = await load("@pb_learn/coach/coach",
                                ["@pb_learn/engine/runtime", "@pb_learn/engine/glossary",
                                 "@pb_learn/coach/guide_panel", "@pb_learn/coach/field_info", "@pb_hub/js/hub_nav"]);
    const { CoachHost, COACH_ACTIONS } = coachMod;
    pb.hookCtx.current = { willStart: [], mounted: [] };
    const host = new CoachHost({}, { bus: { trigger: () => {} } });
    host.setup();
    pb.hookCtx.current = null;
    host.bundle = { screens: CONTENT.screens, global_suggest: [], chrome: CONTENT.chrome, stations: [], guide: true };
    host.state.ready = true;
    host.state.screen = "runpayroll";
    host.state.guide = { fields: FIELDS };
    host._loadGuide = async () => {};
    check(COACH_ACTIONS.has("c-helpall"), "COACH_ACTIONS has c-helpall (the menu item)");
    page();
    startLayer();
    // T8 — the ? key. PLAINWORDS P1b (S3): "?" opens PayAI on every screen
    // again, field help or not; it never lights the labels.
    const key = (extra) => Object.assign({ key: "?", target: doc.body, preventDefault() { this.dp = true; },
                                           stopPropagation() { this.sp = true; } }, extra);
    const realToggle = host.toggle;
    let opens = 0;
    host.toggle = () => { opens += 1; };
    host.state.open = false;
    let ev = key();
    host._onKey(ev);
    check(opens === 1 && !info.helpAllOn() && ev.dp && !ev.sp,
          "P1b: ? on a screen with field help opens PayAI (lights nothing, swallows nothing)");
    host._onKey(key({ target: doc.getElementById("bn") }));
    check(opens === 1, "? while typing in a box: nothing");
    host.state.open = true;
    host._onKey(key());
    check(opens === 1 && !info.helpAllOn(), "PayAI already open: ? does nothing more");
    host.toggle = realToggle;
    host.state.open = true;
    host.menu.open = true;
    const menu = String(host.menuHTML);
    check(menu.includes('data-act="c-helpall"') && menu.includes(E("fhShowAll")), "PayAI's More menu: Show field help");
    check(!menu.includes("lrn-kbd"), "P1b: the menu item no longer shows a ? shortcut");
    host.onClick({ target: { closest: (s) => (s === "[data-act]" ? { dataset: { act: "c-helpall" }, closest: () => null } : null) },
                   preventDefault() {} });
    check(info.helpAllOn(), "… pressing it lights the labels");
    host.menu.open = true;
    check(String(host.menuHTML).includes(E("fhHideAll")), "… and it then reads Hide field help");
    // A screen change: the pin, the line and the light go.
    doc.fire("click", doc.querySelector('[data-lrn-fhl="date_from"] .lrn-i'));
    doc.fire("click", doc.querySelector('.lrn-fieldcard [data-fc="pin"]'));
    const df = doc.getElementById("df");
    df.focus();
    doc.fire("focusin", df);
    check(info.cardPinned() && info.egLine() && info.helpAllOn(), "(before: pinned, a line, the light on)");
    host._ground("payruns");
    check(!info.fieldCardOpen() && !info.cardPinned() && !info.egLine() && !info.helpAllOn(),
          "a screen change releases the pin, removes the line and turns the light off");
    // Guide off: ? is the old helper shortcut; no menu item.
    host.bundle.guide = false;
    host.state.open = false;
    let toggled = 0;
    host.toggle = () => { toggled += 1; };
    host._onKey(key());
    check(!info.helpAllOn() && toggled === 1, "Guide off: ? opens the helper as before, and lights nothing");
    host.state.open = true;
    host.menu.open = true;
    check(!String(host.menuHTML).includes("c-helpall"), "Guide off: no Show field help in the menu");
    host.bundle.guide = true;
    layer.stop();
    host.state.open = true;
    host.menu.open = true;
    check(!String(host.menuHTML).includes("c-helpall"), "a screen with no field help: no menu item");
}


// =================================================================== P1b
/** Pay runs-like board: many cards, each with the same labels; a stage chip
 *  that is a button; a warning sentence with a number; a page-level box. */
function board(n) {
    let cards = "";
    for (let i = 0; i < n; i += 1) {
        cards += `<div class="pk-card" data-coach="pk-card"><span class="pk-chip pk-st-draft">Draft</span>`
            + `<span class="pbr-lbl">Net</span><b>1</b><span class="pbr-lbl">Gross pay</span>`
            + `<div class="pk-warn"><span>${i + 2} payslips have no source data</span></div>`
            + `<button class="pk-go"><span>Waiting on you</span></button></div>`;
    }
    doc.body.innerHTML = `<div class="o_action_manager"><div data-coach="pk-list">${cards}</div>`
        + `<input class="pk-search" placeholder="Search"/><span class="other">Net</span></div>`;
}

const PB_FIELDS = [
    { key: "net", column: "Net pay", columns: ["Net pay", "Thực nhận"], labels: ["Net", "Thực"], anchor: "pk-card",
      plain: "What staff receive.", example: "37,000,000 ₫." },
    { key: "gross", column: "Gross", columns: ["Gross", "Tổng thu nhập"], labels: ["Gross pay"], anchor: "pk-card",
      plain: "Before deductions.", example: "16,000,000 ₫." },
    { key: "unsourced", column: "payslips have no source data", labels: ["{n} payslips have no source data"],
      anchor: "pk-card", plain: "A warning.", example: "3 payslips." },
    { key: "stage", column: "Where it is", anchor: "pk-card", target: ".pk-chip", info: false,
      plain: "Three stops.", example: "Draft." },
    { key: "waiting_on_you", column: "Waiting on you", anchor: "pk-card", plain: "Your turn.", example: "You approve." },
    { key: "search", column: "Find a run", target: ":root input.pk-search", plain: "Type a name.", example: "December." },
];

function t10() {
    console.log("T10 (P1b) the finder: labels, target, every place, the cap");
    // wordMatcher: exact (case aside), {n} = any number.
    const m = info.wordMatcher(["Net pay", "{n} payslips have no source data"]);
    check(m("net pay") && !m("net pay total") && m("3 payslips have no source data") && m("1,204 payslips have no source data")
          && !m("payslips have no source data") && !m("three payslips have no source data"),
          "wordMatcher: exact words, and {n} stands for a number only");
    const money = info.wordMatcher(["Figures do not add up (gap {n})"]);
    check(money("figures do not add up (gap ₫1,200,000)") && money("figures do not add up (gap 1.200.000 ₫)")
          && money("figures do not add up (gap s$12.50)") && !money("figures do not add up (gap )")
          && !money("figures do not add up (gap none)"), "{n} carries its currency sign either side, but needs a digit");
    // The anchor IS the label (a button reading "Contract").
    doc.body.innerHTML = `<div class="o_action_manager"><button class="ppl-contract" data-coach="pe-rowcontract">Contract</button>`
        + `<button class="ppl-contract" data-coach="pe-rowcontract">Contract</button></div>`;
    const rc = info.injectInfo(doc, [{ key: "contract_button", column: "Contract", anchor: "pe-rowcontract", info: false }], () => {});
    const cbs = doc.querySelectorAll('[data-lrn-fhl="contract_button"]');
    check(rc.marked === 2 && cbs.length === 2 && cbs[0].tagName === "BUTTON" && !cbs[0].querySelector(".lrn-i")
          && !cbs[0].hasAttribute("tabindex"), "an anchor that carries the words itself is the label (both rows; a button keeps its own tab stop)");
    // A chip inside a tab button: no tab stop of its own; focusing the tab opens its card.
    doc.body.innerHTML = `<div class="o_action_manager"><div data-coach="wf-time"><button class="tab" id="tb"><span>Timeline</span><span class="n">3</span></button></div></div>`;
    info.injectInfo(doc, [{ key: "timeline", column: "Timeline", anchor: "wf-time", info: false }], () => {});
    const tl = doc.querySelector('[data-lrn-fhl="timeline"]');
    check(tl && tl.tagName === "SPAN" && tl.classList.contains("lrn-fhl-bare") && !tl.hasAttribute("tabindex")
          && !doc.querySelector(".lrn-i"), "info: False on a label inside a tab: marked bare, no (i), no extra tab stop");
    check(info.spellings({ column: "Net pay", columns: ["Net pay", "Thực nhận"], labels: ["Net", "Thực"] }).join("|")
          === "Net pay|Thực nhận|Net|Thực", "spellings: the column (EN, VI) then the labels, once each");
    board(3);
    const live = (k) => doc.querySelectorAll(`[data-lrn-fhl="${k}"]`);
    let r = info.injectInfo(doc, PB_FIELDS, () => {});
    check(live("net").length === 3 && Array.from(live("net")).every((e) => e.textContent.startsWith("Net")),
          "labels: the card says Net where the column is Net pay — all 3 cards marked");
    check(!doc.querySelector(".other").classList.contains("lrn-fhl"), "… only inside the anchor (a Net elsewhere is not the field)");
    check(live("gross").length === 3, "labels: Gross pay");
    check(live("unsourced").length === 3 && live("unsourced")[1].textContent.startsWith("3 payslips"),
          "a label with {n}: the warning with its number, in every card");
    check(live("waiting_on_you").length === 3, "the column's own words inside a button: marked in every card");
    const wBtn = live("waiting_on_you")[0];
    const wi = wBtn.querySelector(".lrn-i");
    check(wi && wi.tagName === "SPAN" && wi.getAttribute("role") === "button" && !wBtn.querySelector("button"),
          "… with a span (i), never a second button inside a button");
    const chips = live("stage");
    check(chips.length === 3 && Array.from(chips).every((c) => c.classList.contains("pk-chip")),
          "target inside the anchor: each card's stage chip");
    check(Array.from(chips).every((c) => !c.querySelector(".lrn-i") && c.classList.contains("lrn-fhl-bare")
          && c.getAttribute("tabindex") === "0"), "a chip target (info: False): no (i) inside, marked itself and reachable by Tab");
    const box = doc.querySelector("input.pk-search");
    check(box.getAttribute("data-lrn-fhl") === "search" && box.classList.contains("lrn-fhl-bare")
          && !box.querySelector(".lrn-i") && !box.hasAttribute("tabindex"),
          "a :root target: a box on the page, marked, never an (i) inside an input, no extra tab stop");
    check(r.missing.length === 0 && r.marked === 3 * 5 + 1, "every field found; 16 places", JSON.stringify(r));
    // Idempotent.
    const nI = doc.querySelectorAll(".lrn-i").length;
    r = info.injectInfo(doc, PB_FIELDS, () => {});
    check(r.added === 0 && r.present === r.marked && doc.querySelectorAll(".lrn-i").length === nI,
          "a second run adds nothing (idempotent)", JSON.stringify(r));
    // Words win over the target: a field whose words match ignores its target.
    board(1);
    info.injectInfo(doc, [Object.assign({}, PB_FIELDS[0], { target: ".pk-chip" })], () => {});
    check(live("net").length === 1 && live("net")[0].tagName === "SPAN" && !live("net")[0].classList.contains("pk-chip"),
          "words first: the target is used only when no words match");
    // A field with neither anchor nor target is skipped; a target nothing matches is missing.
    r = info.injectInfo(doc, [{ key: "x", column: "X" }, { key: "y", column: "Y", target: ".nothing" }], () => {});
    check(!r.marked && JSON.stringify(r.missing) === '["y"]', "no anchor and no target: skipped; a target with no element: missing");
    // A broken selector never throws.
    r = info.injectInfo(doc, [{ key: "z", column: "Z", target: "div[[" }], () => {});
    check(JSON.stringify(r.missing) === '["z"]', "a broken selector: missing, no error");
    // The cap.
    board(70);
    r = info.injectInfo(doc, PB_FIELDS.slice(0, 1), () => {});
    check(live("net").length === info.MAX_PER_FIELD && info.MAX_PER_FIELD === 60, "70 cards: at most 60 places for one field", live("net").length);
    // An element already held by one field stays that field's.
    board(1);
    info.injectInfo(doc, [PB_FIELDS[3], Object.assign({}, PB_FIELDS[3], { key: "stage2" })], () => {});
    check(live("stage").length === 1 && live("stage2").length === 0, "one element, one field");
    // The field list changes: every place of a dropped field is unmarked.
    board(2);
    const lay = new info.InfoLayer(doc, () => PB_FIELDS, () => {});
    lay.run();
    check(live("stage").length === 2 && live("net").length === 2, "(before: two cards marked)");
    lay.getFields = () => PB_FIELDS.filter((f) => f.key !== "stage" && f.key !== "net");
    lay.run();
    const chip = doc.querySelector(".pk-chip");
    check(!live("stage").length && !live("net").length && !doc.querySelector('.lrn-i[data-learn-field="net"]')
          && !chip.hasAttribute("tabindex") && !chip.classList.contains("lrn-fhl-bare") && !chip.hasAttribute("aria-description"),
          "a field leaving the list: every place unmarked, the added tab stop removed");
    check(typeof lay.last.ms === "number", "each run is timed (layer.last.ms)");
    // Cost: 54 cards × 6 fields (node's small DOM is far slower than a browser).
    board(54);
    const big = new info.InfoLayer(doc, () => PB_FIELDS, () => {});
    big.run();
    const t0 = Date.now();
    for (let i = 0; i < 5; i += 1) {
        big.run();
    }
    console.log(`   (node: 54 cards, 6 fields, a re-run takes ~${((Date.now() - t0) / 5).toFixed(1)} ms in the test DOM)`);
    check(doc.querySelectorAll('[data-lrn-fhl="net"]').length === 54, "54 cards: all 54 Net labels marked");
    // removeInfo with no list: everything goes.
    info.removeInfo(doc);
    check(!doc.querySelector(".lrn-fhl") && !doc.querySelector(".lrn-i") && !doc.querySelector("[data-lrn-fhl-tab]"),
          "removeInfo: no mark, no (i), no added tab stop left");
}

async function t11() {
    console.log("T11 (P1b) every place opens its own card; a chip by keyboard");
    board(3);
    info._resetForTest();
    const opened2 = [];
    const card = (k) => PB_FIELDS.find((f) => f.key === k);
    const lay = new info.InfoLayer(doc, () => PB_FIELDS, (key, btn, how) => {
        opened2.push([key, (how && how.via) || "click"]);
        info.openFieldCard(btn, card(key), { via: (how && how.via) || "click", onAction: () => {} });
    }, { blocked: () => false, user: 7 });
    lay.start();
    const nets = doc.querySelectorAll('[data-lrn-fhl="net"]');
    doc.fire("mousemove", nets[2].querySelector(".lrn-i"));
    doc.fire("mouseover", nets[2].querySelector(".lrn-i"));
    await sleep(360);
    check(info.fieldCardOpen() && info.cardState().key === "net" && info.cardState().el === nets[2]
          && nets[2].classList.contains("lrn-fhl-on") && !nets[0].classList.contains("lrn-fhl-on"),
          "hover on the THIRD card's Net: its card opens there (not at the first card)");
    doc.fire("mouseout", nets[2].querySelector(".lrn-i"), { relatedTarget: nets[1] });
    doc.fire("mousemove", nets[1].querySelector(".lrn-i"));
    doc.fire("mouseover", nets[1].querySelector(".lrn-i"));
    await sleep(120);
    check(info.fieldCardOpen() && info.cardState().el === nets[1] && nets[1].classList.contains("lrn-fhl-on")
          && !nets[2].classList.contains("lrn-fhl-on"), "moving to the next card's Net: the card follows (80 ms)");
    info.closeFieldCard(false);
    // Click on the second card's (i) while the first one's card is open: it moves, stays open.
    doc.fire("click", nets[0].querySelector(".lrn-i"));
    doc.fire("click", nets[1].querySelector(".lrn-i"));
    check(info.fieldCardOpen() && info.cardState().el === nets[1], "a press on another card's (i): the card moves there and stays open");
    doc.fire("click", nets[1].querySelector(".lrn-i"));
    check(!info.fieldCardOpen(), "… a second press on that (i) closes it");
    // A tab whose label is marked bare: focusing the TAB opens the card.
    const tabDiv = doc.createElement("div");
    tabDiv.setAttribute("data-coach", "pk-card");
    tabDiv.innerHTML = `<button class="tabx" id="tabx"><span>Waiting on you</span></button>`;
    doc.querySelector(".o_action_manager").appendChild(tabDiv);
    lay.getFields = () => PB_FIELDS.map((f) => (f.key === "waiting_on_you" ? Object.assign({}, f, { info: false }) : f));
    info.removeInfo(doc);
    lay.run();
    const tabx = doc.getElementById("tabx");
    tabx.focus();
    doc.fire("focusin", tabx);
    check(info.fieldCardOpen() && info.cardState().key === "waiting_on_you" && info.cardState().via === "kbd",
          "focus on a tab whose label has help (no (i)): its card opens");
    doc.body.focus();
    doc.fire("focusout", tabx);
    await sleep(10);
    check(!info.fieldCardOpen(), "… and leaving the tab closes it");
    lay.getFields = () => PB_FIELDS;
    info.removeInfo(doc);
    lay.run();
    // A chip with no (i): keyboard focus opens its card, leaving closes it.
    const chip = doc.querySelectorAll('[data-lrn-fhl="stage"]')[1];
    chip.focus();
    doc.fire("focusin", chip);
    check(info.fieldCardOpen() && info.cardState().key === "stage" && info.cardState().via === "kbd"
          && info.cardState().el === chip, "Tab onto a chip: its card opens (keyboard reach, no (i) needed)");
    doc.body.focus();
    doc.fire("focusout", chip);
    await sleep(10);
    check(!info.fieldCardOpen(), "Tab away: the card closes");
    chip.focus();
    doc.fire("focusin", chip);
    const esc = doc.fire("keydown", chip, { key: "Escape" });
    check(!info.fieldCardOpen() && esc.immediateStopped && doc.activeElement === chip, "Escape closes it and focus stays on the chip");
    let pressed = 0;
    chip.addEventListener("click", () => { pressed += 1; });
    doc.fire("click", chip);
    check(pressed === 1 && info.cardState().via === "click", "desktop click on a bare label keeps its help open");
    doc.fire("click", chip);
    check(!info.fieldCardOpen(), "another click closes bare help");
    // Hover on a chip.
    doc.fire("mousemove", chip);
    doc.fire("mouseover", chip);
    await sleep(360);
    check(info.fieldCardOpen() && info.cardState().key === "stage", "hover on a chip opens its card");
    info.closeFieldCard(false);
    // A touch screen: a tap on a chip that is not a button opens its card;
    // a tap on a marked label inside a button keeps doing the button's job.
    HOVERLESS = true;
    const tap = doc.fire("click", chip);
    check(info.fieldCardOpen() && info.cardState().key === "stage" && tap.defaultPrevented,
          "touch: a tap on a chip (no (i), not a button) opens its card");
    doc.fire("click", chip);
    check(!info.fieldCardOpen(), "touch: a second tap closes it");
    lay.getFields = () => PB_FIELDS.map((f) => (f.key === "waiting_on_you" ? Object.assign({}, f, { info: false }) : f));
    info.removeInfo(doc);
    lay.run();
    const inBtn = doc.querySelector('.pk-go [data-lrn-fhl="waiting_on_you"]');
    let went = 0;
    inBtn.closest("button").addEventListener("click", () => { went += 1; });
    const tap2 = doc.fire("click", inBtn);
    check(!info.fieldCardOpen() && went === 1 && !tap2.defaultPrevented, "touch: a tap on a marked label inside a button is the button's");
    HOVERLESS = false;
    lay.getFields = () => PB_FIELDS;
    lay.stop();
}

async function t12() {
    console.log("T12 (P1b S3) the one-time hint");
    const store = {};
    window.localStorage = { getItem: (k) => (k in store ? store[k] : null), setItem: (k, v) => { store[k] = String(v); } };
    board(2);
    info._resetForTest();
    const card = (k) => PB_FIELDS.find((f) => f.key === k);
    const mk = (user, blocked = () => false) => new info.InfoLayer(doc, () => PB_FIELDS, (key, btn, how) => {
        info.openFieldCard(btn, card(key), { via: (how && how.via) || "click", onAction: () => {} });
    }, { blocked, user });
    // No mark visible on screen (zero size): no hint yet.
    let lay = mk(5);
    lay.start();
    check(!info.fieldHint(), "no dotted label visible yet: no hint");
    for (const el of doc.querySelectorAll(".pbr-lbl")) {
        el.rect = { left: 40, top: 100, width: 60, height: 18 };
    }
    lay.run();
    const hint = info.fieldHint();
    check(hint && hint.getAttribute("role") === "status" && hint.textContent.includes(T("fhHint"))
          && hint.querySelector("[data-fhhint]").textContent === T("fhGotIt"),
          "first screen with help: the hint, with Got it", hint && hint.textContent);
    check(hint.style.top === "126px" && hint.style.left === "40px", "… under the first dotted label when there is no room above it (top bar)", `${hint.style.top} ${hint.style.left}`);
    for (const el of doc.querySelectorAll(".pbr-lbl")) {
        el.rect = { left: 40, top: 400, width: 60, height: 18 };
    }
    lay.run();
    check(hint.style.top === "328px", "… and ABOVE it when there is room, so it never covers the label's box", hint.style.top);
    lay.run();
    const bar = doc.createElement("header");
    bar.setAttribute("data-learn-sticky-header", "");
    bar.rect = { left: 0, top: 280, width: 390, height: 100 };
    doc.body.appendChild(bar);
    lay.run();
    check(hint.style.top === "426px", "the hint stays below the sticky actions", hint.style.top);
    bar.remove();
    check(doc.querySelectorAll(".lrn-fh-hint").length === 1, "a re-run never makes a second one");
    doc.fire("click", hint.querySelector("[data-fhhint]"));
    check(!info.fieldHint() && store[`${info.HINT_STORE}.5`] === "1", "Got it: gone, and remembered for this person");
    lay.stop();
    lay = mk(5);
    lay.start();
    check(!info.fieldHint(), "the same person on another screen: never again");
    lay.stop();
    // Another person: shown; their first card opened ends it too.
    lay = mk(6);
    lay.start();
    check(info.fieldHint(), "another person in this browser: shown to them");
    doc.fire("click", doc.querySelector('[data-lrn-fhl="net"] .lrn-i'));
    check(!info.fieldHint() && store[`${info.HINT_STORE}.6`] === "1", "… and the first card they open ends it for good");
    info.closeFieldCard(false);
    lay.stop();
    // A lesson in front: not shown. Storage that throws: shown, no error.
    lay = mk(8, () => true);
    lay.start();
    check(!info.fieldHint(), "a lesson or walkthrough in front: no hint");
    lay.stop();
    window.localStorage = { getItem: () => { throw new Error("blocked"); }, setItem: () => { throw new Error("blocked"); } };
    lay = mk(9);
    lay.start();
    check(!!info.fieldHint(), "storage blocked (a private window): shown, nothing breaks");
    doc.fire("click", info.fieldHint().querySelector("[data-fhhint]"));
    check(!info.fieldHint(), "… and Got it still closes it");
    lay.stop();
    lay = mk(9);
    lay.start();
    lay.stop();
    check(!info.fieldHint(), "the layer stopping (screen change, Guide off) takes the hint away");
    window.localStorage = { getItem: () => null, setItem: () => {} };
}

// =================================================================== T9
function t9() {
    console.log("T9 placement");
    const view = { w: 1440, h: 900 };
    const header = { left: 100, top: 150, right: 140, bottom: 168, width: 40, height: 18 };
    const control = { left: 100, top: 172, right: 300, bottom: 206, width: 200, height: 34 };
    const a = info.placeCard({ anchor: header, control, card: { h: 300 }, view });
    check(a.top === 214 && a.left === 100 && a.side === "below", "a label over a box: the card goes under the BOX", JSON.stringify(a));
    const b = info.placeCard({ anchor: header, card: { h: 300 }, view });
    check(b.top === 176, "no box: under the label", JSON.stringify(b));
    const low = Object.assign({}, header, { top: 700, bottom: 718 });
    const c = info.placeCard({ anchor: low, control: { left: 100, top: 722, right: 300, bottom: 756, width: 200, height: 34 },
                               card: { h: 300 }, view });
    check(c.side === "above" && c.top === 392, "no room below: above the label", JSON.stringify(c));
    // Neither below nor above fits: beside the label AND its box, never on the box.
    const midH = { left: 400, top: 380, right: 480, bottom: 398, width: 80, height: 18 };
    const midC = { left: 400, top: 402, right: 760, bottom: 436, width: 360, height: 34 };
    const f = info.placeCard({ anchor: midH, control: midC, card: { h: 600 }, view });
    check(f.side === "beside" && f.left >= 760 + 12, "no room below or above: beside, clear of the box", JSON.stringify(f));
    const right = { left: 1200, top: 150, right: 1240, bottom: 168, width: 40, height: 18 };
    const d = info.placeCard({ anchor: right, card: { h: 300 }, view, dock: 420 });
    check(d.left + d.width <= 1440 - 420 - 12, "PayAI docked (420 px): never under it", JSON.stringify(d));
    const e = info.placeCard({ anchor: { left: 300, top: 100, right: 340, bottom: 118, width: 40, height: 18 },
                               card: { h: 400 }, view: { w: 390, h: 844 } });
    check(e.width === 366 && e.left === 12 && e.left + e.width <= 390 - 12, "390 px: 366 wide, inside the screen", JSON.stringify(e));
    check(info.CARD_W === 372 && info.placeCard({ anchor: header, card: {}, view }).width === 372, "at most 372 px wide");
}

t1();
t2();
await t3();
t4();
await t5();
await guidedField();
guidedRegions();
t6();
t7();
await t7b();
t9();
t10();
await t11();
await t12();
summary();
