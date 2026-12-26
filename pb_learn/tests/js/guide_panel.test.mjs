/**
 * LEARNREV P2 — the Guide and the (i) field cards, run in node.
 * PAYAI CALM P1 — the five sections above the chat became three cards IN the
 * chat (Screen guide, Fields, Right now); every section assertion below was
 * ported to the card that now carries that part. The new numbered P1 tests
 * (T1–T13) are in calm.test.mjs.
 *
 *   T1  the cards from the real Component treatment Guide (P1's own output,
 *       tests/data/guide_treatment_en.json): the Screen guide card's one line,
 *       amber strip, walkthrough rows and three folds (PAYAI DESK P1); Right
 *       now rows and their buttons; the Fields count; the states (a screen
 *       with no manifest; "no scheme selected"); the actions the buttons make
 *       (bus / openHub / doAction, stubbed); the Pay role card (six choices,
 *       "and N more"), the Ask chips, Vietnamese titles, the Access filter,
 *       and the drawer wiring (fetch, cache, render).
 *   T2  the header finder (pure) and the idempotent (i) injection.
 *
 * Run: node pb_learn/tests/js/guide_panel.test.mjs   (exit 1 on failure)
 */
import fs from "node:fs";
import path from "node:path";
import { check, load, summary, ROOT } from "./harness.mjs";

const pb = globalThis.__pb;
const noop = () => {};

// ---- just enough of a browser
globalThis.document = {
    addEventListener: noop, removeEventListener: noop,
    body: { classList: { add: noop, remove: noop, contains: () => false, toggle: noop } },
    documentElement: { style: { setProperty: noop } },
    querySelector: () => null, querySelectorAll: () => [], activeElement: null,
};
globalThis.window = {
    localStorage: { getItem: () => null, setItem: noop },
    matchMedia: () => ({ matches: false }),
    innerHeight: 800, innerWidth: 1440,
    addEventListener: noop,
};

const CONTENT = JSON.parse(fs.readFileSync(
    path.join(ROOT, "pb_learn", "static", "content", "learn_content.json"), "utf-8"));
const GUIDE = JSON.parse(fs.readFileSync(
    path.join(ROOT, "pb_learn", "tests", "data", "guide_treatment_en.json"), "utf-8"));
const COACH_XML = fs.readFileSync(
    path.join(ROOT, "pb_learn", "static", "src", "coach", "coach.xml"), "utf-8");

const runtime = await load("@pb_learn/engine/runtime");
const panel = await load("@pb_learn/coach/guide_panel", ["@pb_learn/engine/runtime"]);
const info = await load("@pb_learn/coach/field_info",
                        ["@pb_learn/engine/runtime", "@pb_learn/engine/glossary",
                         "@pb_learn/coach/guide_panel"]);
const { RT } = runtime;
RT.chrome = CONTENT.chrome;
RT.lang = "en";
const T = (k) => runtime.T(k);
const clone = (x) => JSON.parse(JSON.stringify(x));
const stations = CONTENT.stations || [];
const acts = (html) => Array.from(String(html).matchAll(/data-act="([a-z-]+)"/g), (m) => m[1]);

// =================================================================== T1
function cardsSuite() {
    console.log("T1 the Screen guide, Fields and Right now cards");
    const ui = { stations, offers: () => true, text: (p) => runtime.tx(p) };
    // PAYAI DESK P1 — the parts are folded: the card as it opens, then with
    // its task and each fold open.
    const open = (card) => panel.guideCardHTML(GUIDE, Object.assign({ card }, ui));
    const gc = open({});
    const task = open({ task: "sc_treatment" });
    const lesson = open({ fold: "lesson" });
    const fits = open({ fold: "fits" });
    const fc = panel.fieldsCardHTML(GUIDE, ui);
    const nc = panel.nowCardHTML(GUIDE, ui);
    // PAYAI CALM P1 — nothing between the header and the chat: no Guide
    // panel, no "Ask" bar; the lesson pane is the only .lrn-guide, and only
    // while a lesson plays, above the chat.
    const guideAt = COACH_XML.indexOf('class="lrn-guide lrn-lpane"');
    const chatAt = COACH_XML.indexOf('t-component="chat.Component"');
    check(!COACH_XML.includes("lrn-gask") && guideAt > 0 && chatAt > guideAt
          && /t-if="lpFront" class="lrn-guide/.test(COACH_XML),
          "no Ask bar; the .lrn-guide element is the lesson pane only (t-if lpFront), above the chat");
    for (const [html, kind] of [[gc, "gcard"], [fc, "gfields"], [nc, "gnow"]]) {
        check(html.includes(`class="lrn-gcard ${kind}`), `the ${kind} card frame`);
    }
    check(gc.includes(runtime.esc(T("screenGuide"))) && fc.includes(runtime.esc(T("gSecFields")))
          && nc.includes(runtime.esc(T("gSecNow"))), "card heads: Screen guide · Fields on this screen · Right now");
    check(!/class="[^"]*tab/.test(gc + fc + nc) && !(gc + fc + nc).includes('role="tab'), "no tabs");
    // The screen part (was: This screen)
    check(gc.includes("Tell the pay scheme what each component is"), "Screen guide: the purpose");
    check(fits.includes('aria-current="page">Component treatment<') && fits.includes('data-act="c-gpath" data-i="0">Mapping<'),
          "You are here: Mapping › Component treatment (Mapping is a door, the tab is here)");
    check(fits.includes('lrn-gchip before') && fits.includes("Formula Engine"), "came from: Formula Engine (grey)");
    check(fits.includes('lrn-gchip after') && fits.includes(">Run<"), "next: Run (indigo outline)");
    check(fits.includes('title="Recompute the pay run so its figures use what you saved."'), "… with its why as the title");
    // Right now (the fixture: one run computed before the last change)
    check((nc.match(/class="lrn-gtodo-i sev-/g) || []).length === 1, "Right now: one numbered row");
    check(nc.includes("was computed before your last change") && nc.includes(runtime.esc(T("gOpenRun"))),
          "… the recompute row has an Open run button");
    check(nc.includes('<span class="lrn-gbadge warn">1</span>'), "… and the card counts it");
    check(gc.includes("lrn-gtop") && gc.includes('data-act="c-gact" data-i="0"') && gc.includes("was computed before your last change"),
          "… and the Screen guide card says it on its amber strip, with the row's own button");
    // Fields
    check((fc.match(/class="lrn-gfield(?: open)?" data-field=/g) || []).length === 6, "Fields: six rows");
    check(fc.includes('<span class="lrn-gbadge mute">6</span>'), "… with a count badge of 6");
    check(!fc.includes("data-gfind"), "… no search box at six fields");
    check(open({ fold: "fields" }).includes('data-act="c-gfields"') && gc.includes(`${runtime.esc(T("fieldsLink"))} (6)`), "… a fold of the Screen guide: Fields (6), with Open field help");
    const seven = clone(GUIDE);
    seven.fields.push(Object.assign({}, seven.fields[0], { key: "x7", column: "Seventh" }));
    check(panel.fieldsCardHTML(seven, {}).includes("data-gfind"), "… a search box above six");
    // Show me how (was: Tasks)
    check(task.includes('data-act="c-scenario" data-key="sc_treatment" data-mode="watch"')
          && task.includes('data-key="sc_treatment" data-mode="try"'),
          "What you can do here: Fix figures that do not add up — Watch and Practise");
    const noWatch = panel.guideCardHTML(GUIDE, { offers: (k, m) => m === "try", card: { task: "sc_treatment" } });
    check(noWatch.includes('data-mode="try"') && !noWatch.includes('data-mode="watch"'), "… a mode the engine does not offer is not drawn");
    // The lesson, the mistakes and the words (was: More about this screen)
    check(lesson.includes('data-act="c-lpstart"') && !lesson.includes('data-act="c-lesson"'), "Lesson: one button, Start the lesson");
    check(fits.includes('data-gloss="payRole"') && fits.includes("lrn-gloss"), "Where this fits: the terms as glossary chips");
    check(lesson.includes(runtime.esc(T("gMistakes"))) && lesson.includes("Setting hours or days to add to net pay"),
          "Lesson: the mistakes it prevents");
    check(!gc.includes("lrn-gfoldb") && !gc.includes('data-gloss="payRole"') && !gc.includes(runtime.esc(T("gMistakes"))),
          "… all folded until pressed");
    check(gc.includes(`${T("gLesson")} · 6 ${T("min")}`), "… and the lesson's minutes on its fold");
}

function rightNowSuite() {
    console.log("T1 Right now rows and their buttons");
    const g = clone(GUIDE);
    g.right_now.items = [
        { key: "needs_answer", count: 3, severity: "warn", names: ["Loan Installment", "KPI Bonus", "Incentive"],
          text: "3 rows still need your answer on Pay role: Loan Installment, KPI Bonus, Incentive.",
          action: { kind: "filter", value: "review" } },
        { key: "type_conflict", count: 1, severity: "warn", text: "1 row's value type says otherwise.",
          action: { kind: "filter", value: "conflict" } },
        { key: "recompute", count: 1, severity: "warn", text: "June was computed before your last change.",
          action: { kind: "open", xmlid: "pb_payhub.action_pb_pay_hub", lens: "runs", lens_key: "pb_lens",
                    focus: "319", context: {} } },
        { key: "rec", count: 1, severity: "info", text: "Open the June run.",
          action: { kind: "open_record", res_model: "hr.payslip.run", res_id: 319 } },
    ];
    const html = panel.nowCardHTML(g, {});
    const buttons = Array.from(html.matchAll(/data-act="c-gact" data-i="(\d)">.*?<\/svg>([^<]+)<\/button>/g), (m) => [m[1], m[2]]);
    check(JSON.stringify(buttons) === JSON.stringify([["0", "Show"], ["1", "Fix"], ["2", "Open run"], ["3", "Open"]]),
          "Show / Fix / Open run / Open, one per action kind", JSON.stringify(buttons));
    check(html.includes("Loan Installment, KPI Bonus, Incentive"), "the hero row names the three components");
    check(html.includes('<span class="lrn-gbadge warn">4</span>'), "four things to do");
    check((html.match(/class="lrn-gnum">(\d)</g) || []).join("") === '<span class="lrn-gnum">1<<span class="lrn-gnum">2<<span class="lrn-gnum">3<<span class="lrn-gnum">4<'
          || /lrn-gnum">1<[\s\S]*lrn-gnum">4</.test(html), "numbered 1 to 4");
    const ok = clone(GUIDE);
    ok.right_now.items = [{ key: "ok", severity: "ok", text: "Nothing needs you here. Save is enabled only when you change a row.", action: null }];
    const okHtml = panel.nowCardHTML(ok, {});
    check(okHtml.includes("lrn-gnum ok") && !okHtml.includes('data-act="c-gact"') && !okHtml.includes("lrn-gbadge warn"),
          "the provider's own ok line: a tick, no button, no count");
    const empty = clone(GUIDE);
    empty.right_now.items = [];
    check(panel.nowCardHTML(empty, {}).includes(runtime.esc(T("gNothingHere"))),
          "a provider with nothing to say: Nothing needs you here");
}

function emptySuite() {
    console.log("T1 the states");
    const bare = {
        screen: { key: "about", name: "About", purpose: "What this system is.", path: [], before: [], after: [] },
        right_now: { ok: false, items: [] }, fields: [], actions: [],
        doors: { station: null, station_name: "", lesson: null, tasks: [], terms: [] },
        lang: "en_US", missing: [panel.NO_MANIFEST],
    };
    // PAYAI CALM P1 — a part with nothing to say is ABSENT from the Screen
    // guide card; the old "No walkthrough / No lesson / No field cards /
    // Nothing live" sentences are never printed inside it.
    const gc = panel.guideCardHTML(bare, {});
    check(gc.includes("What this system is."), "no manifest: the Screen guide card still says what it is for");
    for (const k of ["gNothingLive", "gNoFields"]) {
        check(!gc.includes(runtime.esc(T(k))), `… and never "${T(k)}"`);
    }
    check(!gc.includes('data-act="c-gnow"') && !gc.includes('data-act="c-gfields"') && !gc.includes("lrn-gfold"),
          "… no fold and no link to an empty Right now, Lesson or Fields");
    const now = panel.nowCardHTML(bare, { fallbackNext: "Read the cards from the top." });
    check(now.includes(runtime.esc(T("gNothingLive"))) && now.includes("Read the cards from the top."),
          "a Right now card asked for anyway: Nothing live for this screen yet + the static next sentence");
    check((now.match(/lrn-gfall/g) || []).length === 1, "… the sentence once, and no live list beside it");
    check(panel.fieldsCardHTML(bare, {}).includes(runtime.esc(T("gNoFields"))),
          "… a Fields card asked for at zero fields says so (never an empty box)");

    const noScheme = clone(GUIDE);
    noScheme.right_now = { ok: false, items: [], provider: true };
    noScheme.missing = ["right_now: no scheme selected"];
    const ns = panel.nowCardHTML(noScheme, {});
    check(ns.includes(runtime.esc(T("gNoScheme"))) && ns.includes('data-act="c-gretry"'),
          "missing: no scheme selected → \"No scheme selected: pick one above\" + Retry");
    check(!ns.includes(runtime.esc(T("gNothingLive"))), "… not the no-live-list line");
    check(panel.guideCardHTML(noScheme, {}).includes('data-act="c-gnow"'),
          "… and the Screen guide card links to that reason (no count)");
    const failed = clone(noScheme);
    failed.missing = ["right_now: could not be read"];
    check(panel.nowCardHTML(failed, {}).includes(runtime.esc(T("gReadFailed"))),
          "a provider that failed: its reason + Retry");
    for (const [name, fn] of [["guide", panel.guideCardHTML], ["fields", panel.fieldsCardHTML], ["now", panel.nowCardHTML]]) {
        check(fn(null, {}).includes("lrn-gskel"), `loading (${name}): the skeleton`);
        const err = fn(null, { error: true });
        check(err.includes(runtime.esc(T("gFailed"))) && err.includes('data-act="c-gretry"'), `a failed call (${name}): its reason and a Retry`);
    }
}

function actionSuite() {
    console.log("T1 the actions the buttons make");
    const log = { bus: [], hub: [], act: [] };
    const deps = {
        action: { name: "action-service" },
        bus: { trigger: (name, detail) => log.bus.push([name, detail]) },
        openHub: (svc, opts) => log.hub.push([svc, opts]),
        doAction: (a) => log.act.push(a),
    };
    panel.runAction({ kind: "filter", value: "review" }, deps);
    check(JSON.stringify(log.bus) === JSON.stringify([["pb-learn:act", { kind: "filter", value: "review" }]]),
          "filter → env.bus.trigger('pb-learn:act', {kind:'filter', value})");
    panel.runAction({ kind: "open", xmlid: "pb_formula_studio.action_pb_mapping_studio", lens: "treatment",
                      lens_key: "pb_mode", focus: null, context: { pb_config: 7 } }, deps);
    const [svc, opts] = log.hub[0];
    check(svc === deps.action && opts.xmlid === "pb_formula_studio.action_pb_mapping_studio"
          && opts.lens === "treatment" && opts.lensKey === "pb_mode" && opts.context.pb_config === 7 && !("focus" in opts),
          "open → openHub(action, {xmlid, lens, lensKey, context})", JSON.stringify(opts));
    panel.runAction(GUIDE.right_now.items[0].action, deps);
    check(log.hub[1][1].focus === "319" && log.hub[1][1].lens === "runs",
          "… a cached older Guide's ids still land: focus = the first id", JSON.stringify(log.hub[1][1]));
    panel.runAction({ kind: "open", xmlid: "x.y", config_id: 9 }, deps);
    check(log.hub[2][1].context.pb_config === 9, "… and its config_id becomes pb_config");
    panel.runAction({ kind: "open_record", res_model: "hr.payslip.run", res_id: 319 }, deps);
    check(JSON.stringify(log.act[0]) === JSON.stringify({ type: "ir.actions.act_window", res_model: "hr.payslip.run",
                                                         res_id: 319, views: [[false, "form"]], target: "current" }),
          "open_record → doAction(the record's form, current)");
    const before = log.hub.length;
    check(panel.runAction({ kind: "open", xmlid: "pb_settings.action_pb_settings_hub", lens: "access" }, deps) === null
          && log.hub.length === before, "a door into Access and delegations does nothing (Access ruling)");
}

function accessSuite() {
    console.log("T1 the Access ruling, client side");
    const g = clone(GUIDE);
    g.screen.path = [{ label: "Settings", open: { xmlid: "pb_settings.action_pb_settings_hub" } },
                     { label: "Access and delegations", open: { xmlid: "pb_settings.action_pb_settings_hub", lens: "access" } }];
    g.right_now.items[0].action = { kind: "open", xmlid: "pb_settings.action_pb_settings_hub", lens: "nav" };
    const out = panel.dropAccess(g);
    check(out.screen.path.length === 0, "a path into Access is dropped");
    check(out.right_now.items[0].action === null, "an action into the menu editor is dropped");
    check(GUIDE.screen.path.length === 2 && panel.dropAccess(clone(GUIDE)).screen.path.length === 2,
          "an ordinary path is kept, and the input is never written");
    check(panel.actionButton({ action: { kind: "open", xmlid: "pb_settings.action_pb_settings_hub", lens: "access" } }) === null,
          "… and no button is drawn for one");
    const card = panel.guideCardHTML(out, { card: { fold: "fits" } }) + panel.nowCardHTML(out, {});
    check(!card.includes("Access and delegations") && !/data-act="c-gpath"/.test(card),
          "… so the Screen guide and Right now cards draw no door into Access");
}

function cardSuite() {
    console.log("T1 the Pay role card");
    const role = GUIDE.fields.find((f) => f.key === "pay_role");
    const html = panel.fieldCardHTML(role, { footer: true, watch: true });
    const labels = role.choices.map((c) => c.label);
    check(labels.length === 6 && labels.every((l) => html.includes(`<b>${runtime.esc(l)}</b>`)),
          "the six choices, each in bold", labels.join(" | "));
    check(role.choices.every((c) => html.includes(runtime.esc(c.when))), "… each with when to pick it");
    // PLAINWORDS P1 — "How it is filled" is now the "Where it comes from" tab.
    check(html.includes(runtime.esc(T("fhWhere"))) && html.includes("Set by a person"), "Where it comes from + the set-by chips");
    const shown = (html.match(/class="lrn-fc-chip use"(?! hidden)>/g) || []).length;
    const rest = role.used_by.length - panel.USED_BY_SHOWN;
    check(shown === 6 && html.includes(`and ${rest} more`), `Used by: six chips + "and ${rest} more"`, `shown ${shown}`);
    const wide = Object.assign({}, role, { used_by: Array.from({ length: 33 }, (_x, i) => ({ label: `Reader ${i}` })) });
    check(panel.fieldCardHTML(wide).includes("and 27 more"), "33 readers fold to six + \"and 27 more\"");
    // PLAINWORDS P1 — "If you change it" sits in the "What it changes" tab.
    check(html.includes(runtime.esc(T("fhChanges"))) && html.includes(runtime.esc(role.if_changed)), "What it changes: if you change it");
    check(html.includes('data-fc="guide"') && html.includes('data-fc="watch"'), "footer: Open in the Guide, Watch this field");
    check(html.includes('data-fc="up"') && html.includes('data-fc="down"') && html.includes("thumbs-up"), "… and the thumbs");
    check(!panel.fieldCardHTML(role, {}).includes('data-fc="watch"'), "no Watch when no step points at the field");
    const lane = GUIDE.fields.find((f) => f.derived);
    const lh = panel.fieldCardHTML(lane);
    // PLAINWORDS P1 — a worked-out field's values are listed under Choices
    // (each with its meaning when the manifest gives one), not "What it can say".
    check(lh.includes(runtime.esc(T("fhChoices"))) && lh.includes("Calculated by a formula") && !lh.includes(runtime.esc(T("gValues"))),
          "a derived card: what it can say, worked out from…");
    check(!/odoo/i.test(html + lh), "no brand word in a card");
}

function askSuite() {
    console.log("T1 the Ask chips");
    const g = clone(GUIDE);
    g.right_now.items.unshift({ key: "needs_answer", severity: "warn", names: ["Loan Installment"], text: "x", action: null });
    const chips = panel.askChips(g).map((c) => c.text);
    check(chips[0] === "What reads the pay role?", "What reads the pay role?", chips[0]);
    check(chips[1] === "Why does Loan Installment need my answer?", "Why does Loan Installment need my answer?", chips[1]);
    check(panel.askChips(GUIDE).length === 1, "no needs-answer row, no second question");
    const approvals = { lang: "en_US", right_now: { items: [] },
                        fields: [{ key: "state", column: "Waiting for a decision", label: "Status",
                                   used_by: [{ label: "x" }] }] };
    check(panel.askChips(approvals)[0].text === "What reads the status?",
          "a state-phrase column asks by the field's own name", panel.askChips(approvals)[0].text);
}

function viSuite() {
    console.log("T1 Vietnamese");
    RT.lang = "vi";
    const html = panel.guideCardHTML(GUIDE, { offers: () => true }) + panel.fieldsCardHTML(GUIDE, {})
        + panel.nowCardHTML(GUIDE, {});
    for (const [k, vi] of [["screenGuide", "Hướng dẫn"], ["gSecNow", "Ngay lúc này"],
                           ["gSecFields", "Các trường trên màn hình này"], ["gCanDo", "Bạn làm được gì ở đây"],
                           ["gFits", "Nằm ở đâu"]]) {
        check(html.includes(vi), `${k}: ${vi}`);
    }
    check(panel.fieldCardHTML(GUIDE.fields[2]).includes("Các lựa chọn"), "the card's labels");
    RT.lang = "en";
}

// =================================================================== T2
class El {
    constructor(tag, html = "", opts = {}) {
        this.tagName = tag.toUpperCase();
        this._html = html;
        this.children = [];
        this.attrs = {};
        this.listeners = {};
        this.className = opts.className || "";
        this.parentElement = null;
    }
    get innerHTML() {
        return this._html + this.children.map((c) => c.outerHTML).join("");
    }
    set innerHTML(v) {
        this._html = v;
        this.children = [];
    }
    get outerHTML() {
        const t = this.tagName.toLowerCase();
        return `<${t} class="${this.className}">${this.innerHTML}</${t}>`;
    }
    set type(v) { this.attrs.type = v; }
    appendChild(c) { this.children.push(c); c.parentElement = this; }
    setAttribute(k, v) { this.attrs[k] = String(v); }
    getAttribute(k) { return this.attrs[k]; }
    addEventListener(t, f) { this.listeners[t] = f; }
    querySelector(sel) {
        const m = /data-learn-field="([^"]+)"/.exec(sel);
        return this.children.find((c) => c.className === "lrn-i" && c.attrs["data-learn-field"] === (m && m[1])) || null;
    }
    closest() { return null; }
    remove() {
        if (this.parentElement) {
            this.parentElement.children = this.parentElement.children.filter((c) => c !== this);
        }
    }
}

function fakeBoard(headers) {
    const ths = headers.map((h) => new El("th", h));
    const anchor = new El("table");
    anchor.querySelectorAll = () => ths;
    const doc = {
        createElement: (t) => new El(t),
        querySelectorAll: (sel) => {
            if (sel === '[data-coach="tr-table"]') { return [anchor]; }
            if (sel.startsWith(".lrn-i")) { return ths.flatMap((th) => th.children); }
            return [];
        },
    };
    return { ths, anchor, doc };
}

function finderSuite() {
    console.log("T2 the header finder");
    check(info.norm("Included in<br/>another total") === "Included in another total", "norm: a <br/> is a space");
    check(info.norm("Figures don’t add up") === "Figures don't add up", "norm: a curly apostrophe is straight");
    check(info.norm("  Pay&nbsp;role \n ") === "Pay role", "norm: entities and whitespace");
    const { anchor } = fakeBoard(["Component", "Included in<br/>another total", "Figures don’t add up",
                                  '<span class="pct-th-wrap">Included in another total</span>']);
    const a = info.findHeader(anchor, "Included in another total");
    check(a && a.innerHTML === "Included in<br/>another total", "findHeader matches Included in<br/>another total");
    const b = info.findHeader(anchor, "Figures don't add up");
    check(b && b.innerHTML.includes("Figures don’t add up"), "findHeader matches Figures don’t add up");
    check(info.findHeader(anchor, ["Đã tính trong một tổng khác", "Included in another total"]) === a,
          "either spelling (VI or EN) finds it");
    check(info.findHeader(anchor, "Pay role") === null, "a column that is not drawn: null");
    const { anchor: desk } = fakeBoard(['Value type<select><option>Amount (currency)</option></select>']);
    check(!!info.findHeader(desk, "Value type"), "a label that wraps its own select reads as its words");
    const { anchor: wrapped } = fakeBoard(['<span class="pct-th-wrap">Included in another total</span>']);
    check(!!info.findHeader(wrapped, "Included in another total"), "the one-text header inside its wrap span (LR30)");
}

function injectSuite() {
    console.log("T2 the (i) injection");
    const cols = GUIDE.fields.map((f) => f.column);
    const { ths, doc } = fakeBoard(["Component", ...cols.map((c) => (c === "Included in another total" ? "Included in<br/>another total" : c))]);
    const opened = [];
    const first = info.injectInfo(doc, GUIDE.fields, (key) => opened.push(key));
    check(first.added === 6 && !first.missing.length, "six (i) laid on six headers", JSON.stringify(first));
    const second = info.injectInfo(doc, GUIDE.fields, () => {});
    check(second.added === 0 && second.present === 6, "a second run adds 0 buttons", JSON.stringify(second));
    const btn = ths[3].children[0];
    check(btn && btn.className === "lrn-i" && btn.attrs.type === "button"
          && btn.attrs["aria-label"] === "Explain Pay role" && btn.innerHTML.includes("lrn-i-info"),
          "a real <button>, aria-label \"Explain Pay role\", the info icon");
    let stopped = false;
    btn.listeners.click({ preventDefault: noop, stopPropagation: () => { stopped = true; } });
    check(stopped && opened[0] === "pay_role", "a press opens the card and never reaches the (sortable) header");
    check(ths[0].children.length === 0, "the Component header gets none (no card for it)");
    const noAnchor = info.injectInfo(doc, [{ key: "state", column: "Waiting for a decision", anchor: "" }], noop);
    check(noAnchor.added === 0 && !noAnchor.missing.length, "a field with no anchor gets no (i)");
    const missing = info.injectInfo(doc, [{ key: "zz", column: "Not drawn", anchor: "tr-table" }], noop);
    check(missing.missing[0] === "zz", "a field whose header is not on screen is reported");
    const tile = fakeBoard(["Need review"]);
    tile.ths[0].closest = (sel) => (sel.includes("button") ? { tagName: "BUTTON" } : null);
    info.injectInfo(tile.doc, [{ key: "need_review", column: "Need review", anchor: "tr-table" }], noop);
    const inner = tile.ths[0].children[0];
    check(inner && inner.tagName === "SPAN" && inner.attrs.role === "button" && inner.attrs.tabindex === "0"
          && typeof inner.listeners.keydown === "function",
          "inside a clickable tile the (i) is a span role=button, Tab + Enter/Space");
    info.removeInfo(doc, ["pay_role"]);
    check(ths[3].children.length === 1 && ths[1].children.length === 0, "removeInfo keeps only the named ones");
}

// ============================================================ the drawer
async function drawerSuite() {
    console.log("T1 the drawer wiring");
    const calls = [];
    const doActions = [];
    pb.services.orm = {
        call: async (model, method, args = [], kwargs = {}) => {
            calls.push({ model, method, args, kwargs });
            if (model === "learn.guide" && method === "rpc_guide") { return clone(GUIDE); }
            return null;
        },
    };
    pb.services.action = { currentController: null, doAction: async (a, o) => { doActions.push([a, o]); } };
    pb.services["learn.scenario"] = {
        state: {}, load: async () => {}, forScreen: () => [], steps: () => [],
        get: (k) => (CONTENT.scenarios || []).find((s) => s.key === k) || null,
    };
    const coachMod = await load("@pb_learn/coach/coach",
                                ["@pb_learn/engine/runtime", "@pb_learn/engine/glossary",
                                 "@pb_learn/coach/guide_panel", "@pb_learn/coach/field_info",
                                 "@pb_hub/js/hub_nav"]);
    const { CoachHost, COACH_ACTIONS } = coachMod;
    const hooks = { willStart: [], mounted: [] };
    pb.hookCtx.current = hooks;
    const host = new CoachHost({}, { bus: { trigger: () => {} } });
    host.setup();
    pb.hookCtx.current = null;
    host.place = { tag: "pb_mapping_studio", lens: "treatment", subs: {}, lenses: [], seq: 1, detail: "",
                   ready: true, extra: { config_id: 5 } };
    host.bundle = { screens: CONTENT.screens, global_suggest: [], chrome: CONTENT.chrome, stations,
                    guide: true, collect_questions: false };
    host.state.ready = true;
    host.state.screen = "treatment";
    await host._loadGuide();
    const call = calls.find((c) => c.method === "rpc_guide");
    check(call && JSON.stringify(call.args) === JSON.stringify(["treatment", { config_id: 5 }])
          && call.kwargs.context.lang === "en_US",
          "one rpc_guide(screen, {config_id}) in the helper's language", JSON.stringify(call));
    check(host.state.guide && host.state.guide.fields.length === 6, "the Guide is held for the screen");
    await host._loadGuide();
    check(calls.filter((c) => c.method === "rpc_guide").length === 1, "a second look at the same screen is a cache hit");
    await host._loadGuide({ refresh: true });
    check(calls.filter((c) => c.method === "rpc_guide").length === 2, "an open reads Right now again");
    // PAYAI CALM P1 — the drawer draws the Guide as cards in the stream
    // (the guide-only stream here: no PayAI chat in this harness).
    host.state.open = true;
    const pushed = host._pushCard("gcard");
    const turn = host.state.turns.find((t) => t.id === pushed.id);
    check(turn && turn.kind === "gcard" && turn.screen === "treatment", "the pill pushes a Screen guide card into the stream");
    const html = String(host.turnMarkup(turn));
    check(html.includes('class="lrn-gcard gcard"') && html.includes("Tell the pay scheme"), "… drawn live from the Guide");
    check(host.turnMarkup(turn) === host.turnMarkup(turn), "the same markup object while nothing changed (no flicker)");
    const all = html + host._turnHTML(host._pushCard("gfields"), {}) + host._turnHTML(host._pushCard("gnow"), {});
    const drawn = new Set(acts(all + host._contextHTML({ canAct: true })));
    check([...drawn].every((a) => COACH_ACTIONS.has(a)), "every data-act the cards and the opening card draw is declared", [...drawn].join(","));
    for (const a of ["c-gpath", "c-gscreen", "c-gact", "c-gfield", "c-gretry", "c-gdock", "c-guide", "c-fvguide",
                     "c-gfields", "c-gnow", "c-gpurpose", "c-gtask", "c-gall", "c-gfold"]) {
        check(COACH_ACTIONS.has(a), `COACH_ACTIONS has ${a}`);
    }
    for (const a of ["c-gsec", "c-gshow", "c-gmap"]) {
        check(!COACH_ACTIONS.has(a), `${a} is retired with the sections`);
    }
    host._guideAct(0);
    const [target, opts] = doActions[0] || [];
    check(target === "pb_payhub.action_pb_pay_hub" && opts.additionalContext.pb_lens === "runs"
          && opts.additionalContext.pb_focus === "319",
          "Open run lands on Payroll › Runs with the run's card in focus", JSON.stringify(doActions[0]));
    // The chat's opening card: whatnext goes when there is a live list, a
    // question from the Guide joins the quiet "Or ask" chips.
    const ctx = host._contextHTML({});
    check(!ctx.includes('data-key="whatnext"'), "the whatnext chip is gone where Right now is live");
    check(ctx.includes("What reads the pay role?"), "… \"What reads the pay role?\" joins the chips");
    const answer = { matched: true, key: "screen:treatment", label: { en: "Explain this screen", vi: "x" },
                     blocks: [], source_kind: "screen", guide_door: true, show_me: [] };
    check(host._answerHTML(answer).includes('data-act="c-guide"'), "Explain built from the Guide offers the Screen guide card");
    host.bundle.guide = false;
    check(!host._answerHTML(answer).includes('data-act="c-guide"') && !host.guideShown,
          "switch off: no door, no panel");
    await host._loadGuide();
    check(host.state.guide === null, "switch off: no Guide is fetched or held");
}

cardsSuite();
rightNowSuite();
emptySuite();
actionSuite();
accessSuite();
cardSuite();
askSuite();
viSuite();
finderSuite();
injectSuite();
await drawerSuite();
summary();
