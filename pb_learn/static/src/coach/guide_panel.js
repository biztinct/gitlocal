/** @odoo-module **/
/* =============================================================================
   LEARNREV P2 → PAYAI CALM P1 — the Screen guide, as cards in the one chat.

   PURE ON PURPOSE. Everything here takes the Guide JSON (`learn.guide.
   rpc_guide`, learn_guide.py) plus a small `ui` object and returns HTML or a
   plain decision. No component, no service, no DOM — so the node harness
   (tests/js/guide_panel.test.mjs, tests/js/calm.test.mjs) renders the real
   thing from a fixture, and the drawer (coach.js) owns only state, fetching
   and the click wiring.

   PAYAI CALM P1 (owner decision D1, 2026-12-05): there is no Guide panel above
   the chat any more. The helper is ONE conversation; the Guide's content
   arrives IN it, on request, as three kinds of card:
     gcard    Screen guide — "what can I do here, right now?" (PAYAI DESK P1):
              one line of purpose, the amber strip when something needs the
              person, at most three tasks, then one quiet row of folds
              (Lesson, Fields, Where this fits);
     gfields  Fields on this screen — the rows, each opening its field card;
     gnow     Right now — the numbered list with its Show / Fix / Open buttons.
   A part with nothing to say is ABSENT (an empty box is never drawn). Only the
   newest card of each kind, on the screen it was made for, is live; the
   others render as one quiet line (`quietLineHTML`).

   Every control is a `data-act` the drawer declares in COACH_ACTIONS. None
   reaches a product method from here: `runAction` below opens a screen, asks
   a board to filter itself through the bus, or opens a record's form — the
   same three things a person could do by clicking.

   MINIFIER HAZARD (runtime.js): never a literal space straight after `}` in
   a template literal — SP instead.
   ========================================================================== */
import { T, tx, esc, ic, SP } from "../engine/runtime";

/** The three guide-family turn kinds, in the order they are offered. */
export const GUIDE_KINDS = ["gcard", "gfields", "gnow"];
const KIND_COPY = {
    gcard: ["book-open", "screenGuide"],
    gfields: ["list-checks", "fieldsLink"],
    gnow: ["zap", "gSecNow"],
};

/* The reasons `missing` can hold (learn_guide.py), as the cards say them. */
export const NO_MANIFEST = "no manifest for this screen yet";
export const RN_NONE = "right_now: nothing live for this screen yet";
const RN_COPY = {
    "right_now: no scheme selected": "gNoScheme",
    "right_now: no access": "gNoAccess",
    "right_now: could not be read": "gReadFailed",
    "right_now: not available on this database": "gUnavailable",
};

/** How many "Used by" chips a card shows before "and N more". */
export const USED_BY_SHOWN = 6;
/** A search box over the Fields card above this many fields. */
export const FIND_ABOVE = 6;
/** At most this many big choices and "Or ask" chips on the opening card. */
export const MAX_BIG = 3;
export const MAX_ASK = 4;

/** `{name}` placeholders, filled in. */
export function fmt(text, vars = {}) {
    return String(text || "").replace(/\{(\w+)\}/g, (m, k) =>
        (Object.prototype.hasOwnProperty.call(vars, k) ? String(vars[k]) : m));
}

// ------------------------------------------------------------ the Access ruling
/* Settings › Access and delegations and the menu editor are never offered by
   the Guide (owner ruling 2026-10-13). The server drops them too; this is the
   client half, so a stale or hand-made Guide cannot draw one either. */
const ACCESS_HUB_XMLID = "pb_settings.action_pb_settings_hub";
const ACCESS_LENSES = ["access", "nav"];
/* The content plane's own Access screen. The server drops a before / next
   neighbour that lives only behind the ruling (learn_guide `_neighbours`);
   PAYAI CALM P1 adds the client half for the Screen guide card's chips. */
const ACCESS_SCREENS = ["access"];

export function isAccessTarget(open) {
    return !!open && open.xmlid === ACCESS_HUB_XMLID
        && ACCESS_LENSES.includes(open.lens || "");
}

/** A before / next chip that would open Access and delegations. */
function isAccessNeighbour(n) {
    return !!n && (ACCESS_SCREENS.includes(n.screen) || isAccessTarget(n.open));
}

/** A copy of the Guide with every door into Access removed. */
export function dropAccess(guide) {
    if (!guide || typeof guide !== "object") {
        return guide;
    }
    const out = Object.assign({}, guide);
    const screen = Object.assign({}, guide.screen || {});
    const path = screen.path || [];
    screen.path = path.some((p) => isAccessTarget(p.open)) ? [] : path.slice();
    screen.before = (screen.before || []).filter((n) => !isAccessNeighbour(n));
    screen.after = (screen.after || []).filter((n) => !isAccessNeighbour(n));
    out.screen = screen;
    const rn = Object.assign({ items: [] }, guide.right_now || {});
    rn.items = (rn.items || []).map((i) => (i && i.action && isAccessTarget(i.action)
        ? Object.assign({}, i, { action: null }) : i));
    out.right_now = rn;
    return out;
}

// ------------------------------------------------------------- right now
/** True when the screen has a live list at all (a provider is declared). */
export function hasProvider(guide) {
    const rn = (guide && guide.right_now) || {};
    if (typeof rn.provider === "boolean") {
        return rn.provider;
    }
    const missing = (guide && guide.missing) || [];
    return !missing.includes(RN_NONE) && !missing.includes(NO_MANIFEST);
}

/** PAYAI DESK P1 — a slow live list (manifest `right_now_lazy`) that has not
 *  been asked for yet: nothing is known, so nothing is said. */
export function nowPending(guide) {
    const rn = (guide && guide.right_now) || {};
    return !!rn.lazy && !rn.asked;
}

/** The Guide with its slow list filled in. `answer` is `rpc_right_now`'s, or
 *  null when the call failed: then no items, and the reason. */
export function withNow(guide, answer) {
    const kept = (guide.missing || []).filter((m) => !m.startsWith("right_now:"));
    const now = (answer && answer.right_now) || { ok: false, items: [], provider: true };
    const why = answer ? (answer.missing || []).filter((m) => m.startsWith("right_now:")) : ["right_now: could not be read"];
    return dropAccess(Object.assign({}, guide, {
        right_now: Object.assign({}, now, { lazy: true, asked: true }), missing: kept.concat(why) }));
}

/** The right-now reason worth saying, or "". */
export function rightNowReason(guide) {
    const missing = (guide && guide.missing) || [];
    return missing.find((m) => m.startsWith("right_now:") && m !== RN_NONE) || "";
}

/** Items a person should act on (not the "nothing needs you" line). */
export function actionable(guide) {
    return (((guide && guide.right_now) || {}).items || []).filter((i) => i.severity !== "ok");
}

/** The button an item gets: its label key and icon, or null for none. */
export function actionButton(item) {
    const a = item && item.action;
    if (!a || !a.kind) {
        return null;
    }
    if (a.kind === "filter") {
        return a.value === "conflict" ? { label: "gFix", icon: "check" } : { label: "gShow", icon: "eye" };
    }
    if (a.kind === "open") {
        // "to_fix" (Time) shows the very days the sentence counted.
        const label = { recompute: "gOpenRun", to_fix: "gShow" }[item.key] || "gOpen";
        return isAccessTarget(a) ? null : { label, icon: "arrow-right" };
    }
    if (a.kind === "open_record") {
        return { label: "gOpen", icon: "arrow-right" };
    }
    return null;
}

/**
 * Do what an item's button says. `deps` = {action, openHub, bus, doAction}
 * (the drawer's own services). Returns what was done, for the caller's
 * follow-up (a filter scrolls the board and re-reads "Right now").
 *
 *   filter       the board on screen SETS that chip (`pb-learn:act` bus);
 *   open         a hub (or a screen) with its lens, focus and context;
 *   open_record  that record's form.
 *
 * An older provider's `ids` / `config_id` are read as `focus` / `pb_config`,
 * so a Guide cached across a deploy still lands in the right place.
 */
export function runAction(a, deps = {}) {
    if (!a || !a.kind) {
        return null;
    }
    if (a.kind === "filter") {
        if (deps.bus) {
            deps.bus.trigger("pb-learn:act", { kind: "filter", value: a.value || "" });
        }
        return { kind: "filter", value: a.value || "" };
    }
    if (a.kind === "open") {
        if (isAccessTarget(a) || !a.xmlid) {
            return null;
        }
        const context = Object.assign({}, a.context || {});
        if (!context.pb_config && a.config_id) {
            context.pb_config = a.config_id;
        }
        let focus = a.focus || null;
        if (!focus && Array.isArray(a.ids) && a.ids.length) {
            focus = String(a.ids[0]);
        }
        const opts = { xmlid: a.xmlid, lens: a.lens || undefined, lensKey: a.lens_key || undefined,
                       context };
        if (focus) {
            opts.focus = focus;
        }
        deps.openHub(deps.action, opts);
        return { kind: "open", opts };
    }
    if (a.kind === "open_record") {
        const res_model = a.res_model || a.model;
        const res_id = a.res_id || a.id;
        if (!res_model || !res_id) {
            return null;
        }
        const act = { type: "ir.actions.act_window", res_model, res_id,
                      views: [[false, "form"]], target: "current" };
        deps.doAction(act);
        return { kind: "open_record", act };
    }
    return null;
}

// ------------------------------------------------------------ rendering bits
function chev() {
    return `<span class="lrn-gchev" aria-hidden="true">${ic("chevron-down")}</span>`;
}

function badge(n, tone) {
    return n ? `<span class="lrn-gbadge ${tone || ""}">${esc(String(n))}</span>` : "";
}

function stateLine(icon, text, tone, retry) {
    const btn = retry ? `<button type="button" class="lrn-btn sm ghost lrn-gretry" data-act="c-gretry">${ic("rotate-ccw")}${esc(T("retry"))}</button>` : "";
    return `<div class="lrn-gstate ${tone || ""}" role="status">${ic(icon)}<span>${esc(text)}</span>${btn}</div>`;
}

function skeleton() {
    return `<div class="lrn-gskel" aria-hidden="true"><i></i><i></i><i></i></div>`;
}

/** A card's head: icon badge · title (bold) · a small label on the right. */
function cardHead(icon, title, aside, tone) {
    return `<div class="lrn-gch"><span class="lrn-gchic${tone ? SP + tone : ""}">${ic(icon)}</span><b>${esc(title)}</b>${aside || ""}</div>`;
}

function card(kind, body, extra) {
    return `<div class="lrn-gcard ${kind}${extra ? SP + extra : ""}">${body}</div>`;
}

/** Not loaded yet, or the call failed: the skeleton, or the reason + Retry. */
function pendingBody(ui) {
    return ui.error ? stateLine("alert-triangle", T("gFailed"), "bad", true) : skeleton();
}

// ------------------------------------------------------------- You are here
/** The trail in one wrapped row: before (grey) › path › here (soft) › next
 *  (outline). Every door went through `dropAccess` when the Guide arrived. */
function trailHTML(g) {
    const s = g.screen || {};
    const sep = `<span class="lrn-gsep" aria-hidden="true">${ic("chevron-right")}</span>`;
    const chips = [];
    for (const b of s.before || []) {
        chips.push(`<button type="button" class="lrn-gchip before" data-act="c-gscreen" data-screen="${esc(b.screen)}"
            title="${esc(b.why || "")}"><small>${esc(T("gBefore"))}</small>${esc(b.name)}</button>`);
    }
    const path = s.path || [];
    path.forEach((p, i) => {
        const here = i === path.length - 1;
        chips.push(here
            ? `<span class="lrn-gchip here" aria-current="page">${esc(p.label)}</span>`
            : `<button type="button" class="lrn-gchip path" data-act="c-gpath" data-i="${i}">${esc(p.label)}</button>`);
    });
    for (const a of s.after || []) {
        chips.push(`<button type="button" class="lrn-gchip after" data-act="c-gscreen" data-screen="${esc(a.screen)}"
            title="${esc(a.why || "")}"><small>${esc(T("next"))}</small>${esc(a.name)}</button>`);
    }
    if (!chips.length) {
        return "";
    }
    return `<div class="lrn-gstrip" role="group" aria-label="${esc(T("youAreHere"))}">
        <span class="lrn-gstripl">${ic("map-pin")}${esc(T("youAreHere"))}</span>
        <div class="lrn-gchips">${chips.join(sep)}</div></div>`;
}

// ---------------------------------------------------------------- Right now
function nowListHTML(g, ui) {
    const rn = g.right_now || {};
    const items = rn.items || [];
    if (!hasProvider(g)) {
        // No live list on this screen: the designed empty state, then the
        // screen's one authored sentence as a quiet fallback line — never
        // both a live list and the sentence. (The card is not offered on such
        // a screen; this is what it says if something asks for it anyway.)
        const fall = ui.fallbackNext ? `<p class="lrn-gfall">${esc(ui.fallbackNext)}</p>` : "";
        return `${stateLine("info", T("gNothingLive"), "mute")}${fall}`;
    }
    if (nowPending(g)) {
        return pendingBody({});
    }
    const reason = rightNowReason(g);
    if (reason && !items.length) {
        const copy = RN_COPY[reason] || "gReadFailed";
        return stateLine(copy === "gNoScheme" ? "layers" : "info", T(copy), "note", true);
    }
    if (!items.length) {
        return stateLine("check-circle", T("gNothingHere"), "ok");
    }
    let n = 0;
    const rows = items.map((item, i) => {
        if (item.severity === "ok") {
            return `<li class="lrn-gtodo-i ok"><span class="lrn-gnum ok">${ic("check")}</span>
                <span class="lrn-gtx">${esc(item.text)}</span></li>`;
        }
        n += 1;
        const btn = actionButton(item);
        const press = btn ? `<button type="button" class="lrn-btn sm lrn-gact" data-act="c-gact" data-i="${i}">${ic(btn.icon)}${esc(T(btn.label))}</button>` : "";
        return `<li class="lrn-gtodo-i sev-${esc(item.severity || "info")}"><span class="lrn-gnum">${n}</span>
            <span class="lrn-gtx">${esc(item.text)}</span>${press}</li>`;
    });
    return `<ol class="lrn-gtodo">${rows.join("")}</ol>`;
}

// ---------------------------------------------------------------- Fields
/** The first sentence of a text (all of it when it has no full stop). */
export function firstSentence(text) {
    const t = String(text || "").trim();
    // No look-behind: a parse-time SyntaxError on Safari before 16.4 (OC49).
    const hit = /^[^]*?[.!?](?=\s|$)/.exec(t);
    return hit ? hit[0] : t;
}

/** The one-line summary a Fields row shows under its column name. */
export function fieldLine(card) {
    // PLAINWORDS P1 — the plain meaning first, where a field has one.
    const first = firstSentence(card && (card.plain || (card.derived ? card.filled_by : (card.help || card.filled_by))));
    return first.length > 140 ? `${first.slice(0, 137)}…` : first;
}

/** Does a field row match the search words (column, help, choices)? */
export function fieldMatches(card, query) {
    const q = String(query || "").trim().toLowerCase();
    if (!q) {
        return true;
    }
    const hay = [card.column, card.label, card.help, card.filled_by, card.plain, card.example,
                 ...(card.choices || []).map((c) => c.label),
                 ...(card.values || []).map((v) => v.label)].join(" ").toLowerCase();
    return q.split(/\s+/).every((w) => hay.includes(w));
}

function fieldsListHTML(g, ui) {
    const fields = g.fields || [];
    if (!fields.length) {
        // The card is never offered at zero fields; a stale request says so
        // plainly rather than drawing an empty box.
        return stateLine("info", T("gNoFields"), "mute");
    }
    const q = ui.query || "";
    const find = fields.length > FIND_ABOVE
        ? `<label class="lrn-gfind">${ic("search")}<input type="search" data-gfind="1"
            placeholder="${esc(T("gFindField"))}" aria-label="${esc(T("gFindField"))}" value="${esc(q)}"/></label>`
        : "";
    let shown = 0;
    const rows = fields.map((fc) => {
        const ok = fieldMatches(fc, q);
        shown += ok ? 1 : 0;
        const open = ui.expanded === fc.key;
        // PLAINWORDS P1 — the same card as at the label, without Keep open,
        // Close and Ask PayAI (the person is already in PayAI).
        const body = open
            ? `<div class="lrn-gfcard">${fieldCardHTML(fc, {
                watch: ui.watchFor && ui.watchFor(fc),
                show: !!(ui.showFor && ui.showFor(fc)),
                canFill: !!(ui.fillFor && ui.fillFor(fc)),
                idp: "lrngf",
            })}</div>` : "";
        return `<div class="lrn-gfield${open ? " open" : ""}" data-field="${esc(fc.key)}"${ok ? "" : " hidden"}>
            <button type="button" class="lrn-gfrow" data-act="c-gfield" data-key="${esc(fc.key)}" aria-expanded="${open ? "true" : "false"}">
                <span class="lrn-gftx"><b>${esc(fc.column)}</b><small>${esc(fieldLine(fc))}</small></span>${chev()}</button>${body}</div>`;
    });
    const none = `<p class="lrn-gnomatch"${shown ? " hidden" : ""}>${esc(T("gNoFieldMatch"))}</p>`;
    return `${find}<div class="lrn-gfields">${rows.join("")}</div>${none}`;
}

// ---------------------------------------------------------------- Show me how
const MODE_LABEL = { watch: "scWatch", try: "scPractise", do: "scDo" };
const MODE_ICON = { watch: "play", try: "flask", do: "zap" };

/** LEARNREV P4 (S3) — the walkthrough running beside the drawer. PAYAI CALM
 *  P1: drawn in the drawer's status strip under the header. */
export function playingRow(p) {
    const label = fmt(T("gPlaying"), { n: (p.index || 0) + 1, m: p.total || 1 });
    return `<div class="lrn-gplaying" role="status"><span class="lrn-gplayic">${ic("play")}</span>
        <span class="lrn-gplaytx"><b>${esc(p.name || "")}</b><small>${esc(label)}</small></span>
        <button type="button" class="lrn-btn sm ghost" data-act="c-scstop">${ic("square")}${esc(T("gStop"))}</button></div>`;
}

// ================================= PAYAI DESK P1 — the calmer Screen guide
/** At most this many tasks before "Show all (n)". */
export const MAX_TASKS = 3;

/** A task or field tagged with a tab shows on that tab only. An untagged one
 *  always shows, and so does everything while the tab is not known. */
export function onTab(item, tab) {
    return !tab || !(item && item.tab) || item.tab === tab;
}

/** "Time · Timeline" while the inner tab is known, else the screen's name. */
function cardTitle(g, ui) {
    const s = g.screen || {};
    const tab = ui.tab && s.tabs && s.tabs[ui.tab] ? tx(s.tabs[ui.tab]) : "";
    const path = s.path || [];
    return tab && path.length ? `${path[path.length - 1].label}${SP}·${SP}${tab}` : (s.name || ui.screenName || "");
}

function quietLink(act, label, attrs = "") {
    return `<button type="button" class="lrn-glink" data-act="${act}" ${attrs}><span>${esc(label)}</span></button>`;
}

/** One sentence; "More" opens the whole paragraph in its place. */
function purposeHTML(g, ui, st) {
    const s = g.screen || {};
    const full = String(s.purpose || "").trim();
    const line = firstSentence(s.line || ui.tabLine || full);
    if (!line) {
        return "";
    }
    const longer = !!full && full !== line;
    const open = longer && !!st.purpose;
    const link = longer
        ? quietLink("c-gpurpose", T(open ? "gLess" : "gMore"), `aria-expanded="${open}"`) : "";
    return `<p class="lrn-gpurpose">${esc(open ? full : line)}${SP}${link}</p>`;
}

/** The walkthroughs this person can really start here, on this tab. */
function tasksFor(g, ui) {
    const offers = ui.offers || (() => true);
    const canReach = ui.canReach || (() => true);
    return ((g.doors || {}).tasks || [])
        .filter((t) => onTab(t, ui.tab) && canReach(t.key))
        .map((t) => Object.assign({}, t, { modes: (t.modes || []).filter((m) => MODE_LABEL[m] && offers(t.key, m)) }))
        .filter((t) => t.modes.length);
}

/** "What you can do here": rows that open in place, one at a time. `solid`:
 *  no amber strip, so the open row's first button is the one solid button. */
function tasksHTML(tasks, st, solid) {
    if (!tasks.length) {
        return "";
    }
    const many = tasks.length > MAX_TASKS;
    const rows = (many && !st.all ? tasks.slice(0, MAX_TASKS) : tasks).map((t, i) => {
        const open = st.task === t.key;
        const mins = t.minutes ? `${SP}·${SP}${t.minutes}${SP}${T("min")}` : "";
        const row = `<button type="button" class="lrn-gtrow" data-act="c-gtask" data-key="${esc(t.key)}" aria-expanded="${open}">
            <span class="lrn-gtn" aria-hidden="true">${i + 1}</span><b>${esc(t.name)}</b><small>${esc(T(MODE_LABEL[t.modes[0]]) + mins)}</small></button>`;
        if (!open) {
            return `<div class="lrn-gtask">${row}</div>`;
        }
        const chips = t.modes.map((m, k) => `<button type="button" class="lrn-tchip${solid && !k ? " pri" : ""}"
            data-act="c-scenario" data-key="${esc(t.key)}" data-mode="${esc(m)}">${ic(MODE_ICON[m])}<span>${esc(T(MODE_LABEL[m]))}</span></button>`);
        const about = t.line ? `<p>${esc(t.line)}</p>` : "";
        return `<div class="lrn-gtask open">${row}<div class="lrn-gtmore${st.last === "task" ? " in" : ""}">${about}<div class="lrn-tchips">${chips.join("")}</div></div></div>`;
    });
    const all = many ? quietLink("c-gall", st.all ? T("gLess") : fmt(T("gShowAll"), { n: tasks.length }),
                                 `aria-expanded="${!!st.all}"`) : "";
    return `<div class="lrn-gpart"><div class="lrn-glabel">${esc(T("gCanDo"))}</div>${rows.join("")}${all}</div>`;
}

/** The lesson of `doors.station`: ONE button. It plays in the drawer when it
 *  can, otherwise it opens on the Learn page. Never both. */
function lessonFold(g, ui) {
    const d = g.doors || {};
    if (!d.station) {
        return null;
    }
    const station = (ui.stations || []).find((s) => s.key === d.station) || {};
    const mins = station.duration_min ? `${SP}·${SP}${station.duration_min}${SP}${T("min")}` : "";
    const btn = d.lesson && ui.canPlay !== false
        ? `<button type="button" class="lrn-btn sm" data-act="c-lpstart">${ic("play")}${esc(T("lpStart"))}</button>`
        : `<button type="button" class="lrn-btn sm" data-act="c-lesson" data-station="${esc(d.station)}">${ic("book-open")}${esc(T("openLesson"))}</button>`;
    const mistakes = (station.outline || {}).mistakes || [];
    const wrong = mistakes.length
        ? `<div class="lrn-glabel">${esc(T("gMistakes"))}</div><ul class="lrn-gmist">${mistakes.map((m) =>
            `<li>${ic("alert-triangle")}<span>${esc(ui.text ? ui.text(m) : String(m))}</span></li>`).join("")}</ul>` : "";
    return { key: "lesson", icon: "grad-cap", label: `${T("gLesson")}${mins}`,
             body: `<div class="lrn-glesson"><b>${esc(d.station_name || "")}</b>${btn}</div>${wrong}` };
}

function fieldsFold(g, ui) {
    const fields = (g.fields || []).filter((f) => onTab(f, ui.tab));
    if (!fields.length) {
        return null;
    }
    const rows = fields.map((f) => `<div><dt>${esc(f.column)}</dt><dd>${esc(fieldLine(f))}</dd></div>`);
    return { key: "fields", icon: "list-checks", label: `${T("fieldsLink")}${SP}(${fields.length})`,
             body: `<dl class="lrn-gfl">${rows.join("")}</dl>${quietLink("c-gfields", T("gFieldHelp"))}` };
}

function fitsFold(g) {
    const terms = (g.doors || {}).terms || [];
    // The glossary's own hovercard: `.lrn-gloss` is what it listens for.
    const words = terms.length ? `<div class="lrn-glabel">${esc(T("gTerms"))}</div><div class="lrn-gterms">${terms.map((t) =>
        `<span class="lrn-gloss lrn-gterm" data-gloss="${esc(t.key)}" tabindex="0" role="term">${esc(t.term)}</span>`).join("")}</div>` : "";
    const body = trailHTML(g) + words;
    return body ? { key: "fits", icon: "map-pin", label: T("gFits"), body } : null;
}

/** One quiet row of three folds, one open at a time; an empty one is absent. */
function foldsHTML(g, ui, st) {
    const folds = [lessonFold(g, ui), fieldsFold(g, ui), fitsFold(g)].filter(Boolean);
    if (!folds.length) {
        return "";
    }
    const tabs = folds.map((f) => `<button type="button" class="lrn-gfold${st.fold === f.key ? " on" : ""}" data-act="c-gfold"
        data-key="${f.key}" aria-expanded="${st.fold === f.key}">${ic(f.icon)}<span>${esc(f.label)}</span></button>`);
    const open = folds.find((f) => f.key === st.fold);
    const body = open ? `<div class="lrn-gfoldb${st.last === "fold" ? " in" : ""}">${open.body}</div>` : "";
    return `<div class="lrn-gfolds">${tabs.join("")}</div>${body}`;
}

/* A live list that could not answer, for a reason the person can do something
   about (pick a scheme, try again): a quiet link to it, never a strip. */
const RN_FIXABLE = ["right_now: no scheme selected", "right_now: could not be read"];

// ============================================================ the three cards
/**
 * The Screen guide card. `ui`:
 *   error       the call failed (the reason and a Retry show)
 *   screenName  the name to head the card with until the Guide has arrived
 *   tab         the inner tab on show ("" when not known)
 *   tabLine     the hub tab's own line, when the screen is that tab
 *   offers(key, mode), canReach(key), stations, text(pair), canPlay
 *   card        what the person opened: {purpose, task, all, fold, last}
 * Loading is simply "no Guide yet": the skeleton.
 *
 * ONE solid button at most: the strip's, else the open task's first one.
 * With neither there is none, because nothing has been chosen yet.
 */
export function guideCardHTML(guide, ui = {}) {
    // The Access ruling (ledger C8): the drawer already filtered the Guide
    // when it arrived; the card filters again, so no caller can draw a door.
    const g = guide ? dropAccess(guide) : null;
    const st = ui.card || {};
    const name = g ? cardTitle(g, ui) : ui.screenName || "";
    const head = cardHead("book-open", name, `<span class="lrn-gaside">${esc(T("screenGuide"))}</span>`);
    if (!g) {
        return card("gcard", `${head}${pendingBody(ui)}`);
    }
    const strip = topStripHTML(g);
    // A slow list that failed or is still on its way says nothing here.
    const why = !strip && hasProvider(g) && !g.right_now.lazy && RN_FIXABLE.includes(rightNowReason(g))
        ? `<div>${quietLink("c-gnow", T("nowLink"))}</div>` : "";
    const parts = [head, purposeHTML(g, ui, st), strip || why, tasksHTML(tasksFor(g, ui), st, !strip),
                   foldsHTML(g, ui, st)];
    // Once something was opened the card itself no longer slides in again.
    return card("gcard", parts.join(""), st.last ? "still" : "");
}

/** The Fields card: head + count, the find box above six, the rows; a row
 *  opens the full field card in place. `ui`: query, expanded, watchFor. */
export function fieldsCardHTML(g, ui = {}) {
    const n = ((g && g.fields) || []).length;
    const head = cardHead("list-checks", T("gSecFields"), badge(n, "mute"));
    return card("gfields", `${head}${g ? fieldsListHTML(g, ui) : pendingBody(ui)}`);
}

/** The Right now card: head + amber count, the numbered list and every
 *  reason state with Retry. `ui`: loading, error, fallbackNext. */
export function nowCardHTML(g, ui = {}) {
    const n = actionable(g).length;
    const head = cardHead("zap", T("gSecNow"), badge(n, "warn"), "warn");
    return card("gnow", `${head}${g ? nowListHTML(g, ui) : pendingBody(ui)}`, ui.loading ? "busy" : "");
}

/** An older guide-family turn (another screen, or not the newest of its
 *  kind): one quiet line, no buttons. `name` is the screen it was about. */
export function quietLineHTML(kind, name) {
    const [icon, label] = KIND_COPY[kind] || KIND_COPY.gcard;
    const tail = name ? `:${SP}${esc(name)}` : "";
    return `<div class="lrn-gold">${ic(icon)}<span>${esc(T(label))}${tail}</span></div>`;
}

/** A guide-family turn is live only while it is about the screen on show AND
 *  is the newest of its kind (`ctx.live[kind]` holds that turn's id). */
export function isLiveGuideTurn(turn, ctx = {}) {
    return !!turn && GUIDE_KINDS.includes(turn.kind)
        && !!ctx.live && ctx.live[turn.kind] === turn.id
        && (turn.screen || "") === (ctx.screen || "");
}

const SEVERITY = ["warn", "info"];

/** The Screen guide's amber strip: the most serious item in its own words,
 *  and its button. Any others are one press away ("+2 more"). */
function topStripHTML(g) {
    const act = actionable(g);
    if (!act.length) {
        return "";
    }
    const rank = (i) => (SEVERITY.includes(i.severity) ? SEVERITY.indexOf(i.severity) : SEVERITY.length);
    const top = act.reduce((best, i) => (rank(i) < rank(best) ? i : best));
    const text = String(top.text || "");
    // The sentence normally says its number; add it only when it does not.
    const count = top.count > 1 && !/\d/.test(text) ? `<b>${esc(String(top.count))}</b>${SP}` : "";
    const more = act.length > 1 ? quietLink("c-gnow", fmt(T("gPlusMore"), { n: act.length - 1 })) : "";
    const own = actionButton(top);
    const btn = own
        ? `<button type="button" class="lrn-btn sm pri" data-act="c-gact" data-i="${g.right_now.items.indexOf(top)}">${ic(own.icon)}${esc(T(own.label))}</button>`
        : `<button type="button" class="lrn-btn sm pri" data-act="c-gnow">${esc(T("seeThem"))}</button>`;
    return `<div class="lrn-nowstrip lrn-gtop" role="status"><span class="lrn-nowic">${ic("zap")}</span>
        <p>${count}${esc(text)}${more ? SP + more : ""}</p>${btn}</div>`;
}

// ============================================================ the opening card
/** The amber strip: only when something really needs the person. One button —
 *  that row's own action when there is exactly one row and it has one,
 *  otherwise "See them" (the Right now card). */
export function nowStripHTML(g) {
    const act = actionable(g);
    if (!g || !act.length) {
        return "";
    }
    const items = (g.right_now || {}).items || [];
    const first = act[0];
    const label = fmt(T(act.length === 1 ? "needsYouOne" : "needsYouMany"), { n: act.length });
    const own = act.length === 1 ? actionButton(first) : null;
    const btn = own
        ? `<button type="button" class="lrn-btn sm pri" data-act="c-gact" data-i="${items.indexOf(first)}">${ic(own.icon)}${esc(T(own.label))}</button>`
        : `<button type="button" class="lrn-btn sm" data-act="c-gnow">${esc(T("seeThem"))}</button>`;
    return `<div class="lrn-nowstrip" role="status"><span class="lrn-nowic">${ic("zap")}</span>
        <p><b>${esc(label)}</b><span>${esc(first.text || "")}</span></p>${btn}</div>`;
}

function bigChoice(icon, title, line, attrs) {
    return `<button type="button" class="lrn-big" ${attrs}><span class="lrn-bigic">${ic(icon)}</span>
        <span class="lrn-bigtx"><b>${esc(title)}</b><small>${esc(line)}</small></span><span class="lrn-biggo" aria-hidden="true">${ic("chevron-right")}</span></button>`;
}

function askChip(icon, label, attrs) {
    return `<button type="button" class="lrn-ochip" ${attrs}>${ic(icon)}<span>${esc(label)}</span></button>`;
}

/**
 * The opening card with the Guide on: greeting, the now strip, at most three
 * big choices, then at most four quiet "Or ask" chips — none repeating a big
 * choice. "Screen guide" is offered once here (and in the header), never in
 * a row above the typing box (owner decision D3).
 *
 * `ui`:
 *   first     the person's given name (`givenName`; "" says "Hi." alone)
 *   screen    the screen's name ("" drops "You are on …")
 *   moved     a later card, after a screen change: no greeting
 *   suggest   the screen's own questions [{key, label}] (label already in
 *             the reader's language)
 *   live      the screen has a live list (whatnext is its Right now)
 *   canAct    PayAI may act for this person ("What can you do?")
 *   practise  the screen has something to practise
 */
export function openingCardHTML(g, ui = {}) {
    const hello = [];
    if (!ui.moved) {
        // PAYAI CALM P2 (S5) — no name known: "Hi." alone, never "Hi ."
        hello.push(ui.first ? esc(fmt(T("hiName"), { name: ui.first })) : esc(T("hiNoName")));
    }
    if (ui.screen) {
        hello.push(fmt(esc(T("youAreOn")), { screen: `<em>${esc(ui.screen)}</em>` }));
    }
    const line1 = hello.length ? `<span class="lrn-hello1">${hello.join(SP)}</span>` : "";
    const head = `<p class="lrn-hello">${line1}<span class="lrn-hello2">${esc(T("howHelp"))}</span></p>`;
    const strip = nowStripHTML(g);

    const big = [bigChoice("book-open", T("screenGuide"), T("screenGuideSub"), 'data-act="c-guide"')];
    const nf = ((g && g.fields) || []).length;
    if (nf) {
        big.push(bigChoice("list-checks", T("fieldsQ"), fmt(T("fieldsSub"), { n: nf }), 'data-act="c-gfields"'));
    }
    const suggest = ui.suggest || [];
    const firstQ = suggest.find((i) => i.key !== "whatnext") || null;
    let canDoTaken = false;
    if (big.length < MAX_BIG && firstQ) {
        big.push(bigChoice("help-circle", firstQ.label, T("commonQ"),
            `data-act="c-suggest" data-key="${esc(firstQ.key)}" data-label="${esc(firstQ.label)}"`));
    } else if (big.length < MAX_BIG && ui.canAct) {
        canDoTaken = true;
        big.push(bigChoice("sparkles", T("whatCanYouDo"), T("canDoSub"),
            `data-act="c-say" data-text="${esc(T("whatCanYouDo"))}"`));
    }

    // "Or ask": what the old "Not sure what to ask?" offered, minus the big
    // choice above. The whatnext question goes where Right now is live.
    const asks = [];
    for (const i of suggest.filter((x) => !(ui.live && x.key === "whatnext")).slice(0, MAX_ASK)) {
        if (firstQ && i.key === firstQ.key) {
            continue;
        }
        asks.push(askChip("help-circle", i.label, `data-act="c-suggest" data-key="${esc(i.key)}" data-label="${esc(i.label)}"`));
    }
    for (const q of g ? askChips(g) : []) {
        asks.push(askChip("help-circle", q.text, `data-act="c-say" data-text="${esc(q.text)}"`));
    }
    if (ui.canAct && !canDoTaken) {
        asks.push(askChip("sparkles", T("whatCanYouDo"), `data-act="c-say" data-text="${esc(T("whatCanYouDo"))}"`));
    }
    if (ui.practise) {
        asks.push(askChip("flask", T("letMePractise"), 'data-act="c-practise-here"'));
    }
    const shown = asks.slice(0, MAX_ASK);
    const or = shown.length
        ? `<div class="lrn-oask"><div class="lrn-olabel">${esc(T("orAsk"))}</div><div class="lrn-ochips">${shown.join("")}</div></div>`
        : "";
    return `<div class="lrn-open">${head}${strip}<div class="lrn-bigs">${big.slice(0, MAX_BIG).join("")}</div>${or}</div>`;
}

// ============================================================ PAYAI CALM P2
/* The calm details. Pure, like everything above: the drawer (coach.js) and
   the PayAI chat decide WHEN, these decide WHAT is drawn. */

/** A screen's own question that only says "explain this screen" in other
 *  words. The Screen guide pill already offers it (owner decision D3), so the
 *  suggestion row and the moved-screen block never repeat it. */
const SAME_AS_GUIDE = ["whatpage"];
/** The suggestion row is hidden when showing it would leave the stream less
 *  than this much height (a phone with its keyboard open). */
export const MIN_STREAM_PX = 320;
/** The row's height before it was ever drawn (one line of chips + its gap). */
export const ROW_PX = 44;
/** At most this many chips in the row above the typing box. */
export const MAX_ROW = 4;
/** At most this many choices after a screen change. */
export const MAX_MOVED = 3;

const norm = (s) => String(s || "").trim().replace(/\s+/g, " ").toLowerCase();

// ------------------------------------------------------- S5 the given name
/* Letters only Vietnamese writes (ă â đ ê ô ơ ư, any case), and a vowel that
   carries a tone mark (grave, acute, tilde, hook above, dot below), read off
   the decomposed form so "ế" (e + circumflex + acute) counts. */
const VI_LETTER = /[ăâđêôơưĂÂĐÊÔƠƯ]/;
const VI_TONE = /[aeiouy][̛̂̆]?[̣̀́̃̉]/i;

/** The name a greeting uses. A Vietnamese name is written family name first
 *  ("Nguyễn Văn An"), so the given name is the LAST word — used when the
 *  helper speaks Vietnamese or the name itself is written in Vietnamese.
 *  Otherwise the first word. "" when there is no name. */
export function givenName(name, lang) {
    const words = String(name || "").trim().split(/\s+/).filter(Boolean);
    if (!words.length) {
        return "";
    }
    const full = words.join(" ");
    const vi = String(lang || "").toLowerCase().startsWith("vi")
        || VI_LETTER.test(full) || VI_TONE.test(full.normalize("NFD"));
    return vi ? words[words.length - 1] : words[0];
}

// ------------------------------------------------------- S1 the Earlier fold
/**
 * Which turns fold under "Earlier · N answers": the run of history markers
 * the stream STARTS with, when there are at least two. A marker after any
 * other turn is never folded. `opts.open` is the drawer's fold state; a row
 * whose answer is drawn keeps the group open. Null when nothing folds.
 */
export function earlierGroups(turns, opts = {}) {
    const list = Array.from(turns || []);
    const run = [];
    for (const t of list) {
        if (!t || t.kind !== "marker") {
            break;
        }
        run.push(t);
    }
    if (run.length < 2) {
        return null;
    }
    const expanded = run.some((t) => !!t.expanded);
    return { head: run[0].id, ids: run.map((t) => t.id), n: run.length, open: !!opts.open || expanded };
}

/** The time a history row was written, on the right of the row: "08:40"
 *  today, otherwise the day ("4 Dec"). The server sends UTC without a zone. */
export function clockOf(ts, lang, now) {
    const raw = String(ts || "").trim();
    if (!raw) {
        return "";
    }
    let iso = raw.replace(" ", "T").replace(/(\.\d{3})\d+/, "$1");
    if (!/(Z|[+-]\d\d:?\d\d)$/.test(iso)) {
        iso += "Z";
    }
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) {
        return "";
    }
    const today = now ? new Date(now) : new Date();
    if (d.toDateString() === today.toDateString()) {
        return `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
    }
    try {
        return new Intl.DateTimeFormat(String(lang || "").startsWith("vi") ? "vi-VN" : "en-GB",
                                       { day: "numeric", month: "short" }).format(d);
    } catch {
        return d.toISOString().slice(0, 10);
    }
}

/**
 * The Earlier fold: ONE centred quiet pill, and — open — the N rows in place.
 * Each row: its line, the time on the right; pressing a row draws (or hides)
 * its answer under it, exactly as "Show again" does. `ui`: lang, now, and
 * the drawer's own renderers — line(turn) (the marker's icon + label, as its
 * turn draws it), again(turn) (its answer can be drawn again) and
 * answerHTML(answer, opts).
 */
export function earlierHTML(group, turns, ui = {}) {
    if (!group || group.n < 2) {
        return "";
    }
    const label = fmt(T("earlierN"), { n: group.n });
    const pill = `<button type="button" class="lrn-earlier" data-act="c-earlier" aria-expanded="${group.open ? "true" : "false"}">${ic("history")}<span>${esc(label)}</span></button>`;
    if (!group.open) {
        return `<div class="lrn-efold">${pill}</div>`;
    }
    const byId = new Map(Array.from(turns || []).map((t) => [t.id, t]));
    const rows = group.ids.map((id) => {
        const t = byId.get(id);
        if (!t) {
            return "";
        }
        const time = clockOf(t.timestamp, ui.lang, ui.now);
        const when = time ? `<i>${esc(time)}</i>` : "";
        const line = `${ui.line ? ui.line(t) : `<span>${esc(t.label || "")}</span>`}${when}`;
        const row = ui.again && ui.again(t)
            ? `<button type="button" class="lrn-ebtn" data-act="c-again" aria-expanded="${t.expanded ? "true" : "false"}">${line}</button>`
            : `<div class="lrn-ebtn off">${line}</div>`;
        const body = t.expanded && ui.answerHTML
            ? `<div class="lrn-tmore">${ui.answerHTML(t.expanded, { simpler: t.simpler })}</div>` : "";
        return `<div class="lrn-erow${t.expanded ? " open" : ""}" data-turn="${esc(id)}">${row}${body}</div>`;
    });
    return `<div class="lrn-efold open">${pill}<div class="lrn-eold" role="group" aria-label="${esc(label)}">${rows.join("")}</div></div>`;
}

// -------------------------------------------------- S2 the suggestion row
/**
 * The single line of quiet chips directly above the typing box. `ui`:
 *   asked      the person has sent something on THIS screen (before that the
 *              opening card offers the choices — never both at once)
 *   last       the last thing the person asked (never offered again)
 *   suggest    this screen's own questions [{key, label}]
 *   canAct     PayAI may act for this person ("What can you do?")
 *   choices    a block of choices is live in the stream (the opening card
 *              after a reload, or "You moved to …" before anything is said
 *              on the new screen) — it offers the choices, never both
 *   lesson     a lesson is in front;  recording  the microphone is open
 *   roomy      false: the stream would be left under MIN_STREAM_PX
 * Never "Screen guide" and never "Explain this screen" (owner decision D3).
 * "" when hidden or when there is nothing to offer (no empty row).
 */
export function suggestRowHTML(ui = {}) {
    if (!ui.asked || ui.choices || ui.lesson || ui.recording || ui.roomy === false) {
        return "";
    }
    const last = norm(ui.last);
    const banned = [norm(T("screenGuide")), norm(T("explainScreen"))];
    const seen = new Set([last, ...banned]);
    const room = ui.canAct ? MAX_ROW - 1 : MAX_ROW;
    const chips = [];
    for (const q of ui.suggest || []) {
        const label = String((q && q.label) || "").trim();
        if (!label || SAME_AS_GUIDE.includes(q.key) || seen.has(norm(label)) || chips.length >= room) {
            continue;
        }
        seen.add(norm(label));
        chips.push(`<button type="button" class="lrn-schip" data-act="c-suggest" data-key="${esc(q.key)}" data-label="${esc(label)}">${ic("help-circle")}<span>${esc(label)}</span></button>`);
    }
    const can = T("whatCanYouDo");
    if (ui.canAct && !seen.has(norm(can))) {
        chips.push(`<button type="button" class="lrn-schip" data-act="c-say" data-text="${esc(can)}">${ic("sparkles")}<span>${esc(can)}</span></button>`);
    }
    if (!chips.length) {
        return "";
    }
    return `<div class="lrn-srow" role="group" aria-label="${esc(T("suggestedQs"))}">${chips.slice(0, MAX_ROW).join("")}</div>`;
}

/** Does the suggestion row leave the stream its room? `streamPx` is the
 *  stream's height as measured now, `rowPx` the row's own height when it is
 *  drawn (0 when it is not): the answer is the same either way, so showing
 *  or hiding the row never makes it flip back. */
export function rowFits(streamPx, rowPx) {
    const drawn = Number(rowPx) > 0 ? Number(rowPx) : 0;
    const row = drawn || ROW_PX;
    return (Number(streamPx) || 0) + drawn - row >= MIN_STREAM_PX;
}

// --------------------------------------------- S3 the moved-screen choices
/**
 * After a screen change mid-conversation: "You moved to {screen}", then a
 * COMPACT block — the amber strip only when something needs the person, and
 * at most three one-line choices (Screen guide · Fields (n) · the screen's
 * first own question). No greeting, no big tiles, no "Or ask", no promise.
 * Guide off: the screen's first two questions, nothing else. `ui`:
 *   guideOn, screen (its short name), suggest [{key, label}],
 *   asked [text] — what the person already asked in this conversation: a
 *   question they have asked is not offered again
 */
export function movedCardHTML(guide, ui = {}) {
    const g = guide ? dropAccess(guide) : null;
    const name = ui.screen ? fmt(T("movedTo"), { screen: ui.screen }) : "";
    const head = name
        ? `<div class="lrn-tdivider lrn-mhead"><span>${ic("map-pin")}${esc(name)}</span></div>` : "";
    const asked = new Set((ui.asked || []).map((t) => norm(t)));
    const own = (ui.suggest || []).filter((q) => q && q.label && !SAME_AS_GUIDE.includes(q.key)
        && !asked.has(norm(q.label)));
    const qChip = (q) => `<button type="button" class="lrn-ochip" data-act="c-suggest" data-key="${esc(q.key)}" data-label="${esc(q.label)}">${ic("help-circle")}<span>${esc(q.label)}</span></button>`;
    const chips = [];
    let strip = "";
    if (!ui.guideOn) {
        chips.push(...own.slice(0, 2).map(qChip));
    } else {
        strip = nowStripHTML(g);
        chips.push(`<button type="button" class="lrn-ochip" data-act="c-guide">${ic("book-open")}<span>${esc(T("screenGuide"))}</span></button>`);
        const nf = ((g && g.fields) || []).length;
        if (nf) {
            chips.push(`<button type="button" class="lrn-ochip" data-act="c-gfields">${ic("list-checks")}<span>${esc(T("fieldsLink"))}${SP}(${nf})</span></button>`);
        }
        const firstQ = own.find((q) => q.key !== "whatnext");
        if (firstQ) {
            chips.push(qChip(firstQ));
        }
    }
    const row = chips.length
        ? `<div class="lrn-ochips lrn-mchips">${chips.slice(0, MAX_MOVED).join("")}</div>` : "";
    return `<div class="lrn-moved">${head}${strip}${row}</div>`;
}

// ---------------------------------------------------------------- the card
/* PLAINWORDS P1 (S3) — the card answers "what is this?" first: the column
   name, the plain meaning, the amber example, then the rest one press away
   in tabs (Choices · What it changes · Where it comes from · the note), then
   what the person can do. A part with no content is ABSENT: no empty box, no
   empty tab, and with one tab's worth there is no tab strip at all. A card
   whose manifest has no plain words yet reads exactly as before: the field's
   own help (or how it is worked out) leads. */

/** The tabs, in the order they are offered; the first with content opens. */
export const FC_TABS = ["choices", "changes", "where", "note"];
/** `note_kind` → the note tab's heading (and its icon). */
export const NOTE_HEAD = { mistake: "fhMistake", know: "fhKnow", do: "fhDo" };
const NOTE_ICON = { mistake: "alert-triangle", know: "lightbulb", do: "arrow-right" };
const TAB_LABEL = { choices: "fhChoices", changes: "fhChanges", where: "fhWhere" };

/** Text split into paragraphs on a blank line, each one escaped. */
function paras(text, cls) {
    return String(text || "").split(/\n\s*\n/).map((p) => p.trim()).filter(Boolean)
        .map((p) => `<p class="${cls}">${esc(p)}</p>`).join("");
}

/** What the card leads with when the manifest has no plain words yet:
 *  today's line (the field's own help; how a worked-out value is made). */
function leadOf(card) {
    return card.derived ? (card.filled_by || "") : (card.help || "");
}

/**
 * The tabs this card has content for, in FC_TABS order: [{key, label, html}].
 * Pure: the floating card and the Fields row draw the same list.
 */
export function fieldTabs(card) {
    if (!card) {
        return [];
    }
    const out = [];
    const list = (card.derived ? card.values : card.choices) || [];
    if (list.length) {
        out.push({ key: "choices", html: `<ul class="lrn-fc-choices">${list.map((c) =>
            `<li><b>${esc(c.label)}</b>${c.when ? `<span>${esc(c.when)}</span>` : ""}</li>`).join("")}</ul>` });
    }
    const used = card.used_by || [];
    if (used.length || card.if_changed) {
        let html = "";
        if (used.length) {
            const chips = used.map((u, i) => `<span class="lrn-fc-chip use"${i < USED_BY_SHOWN ? "" : " hidden"}>${esc(u.label)}</span>`).join("");
            const rest = used.length - USED_BY_SHOWN;
            const more = rest > 0 ? `<button type="button" class="lrn-fc-more" data-fcmore="1" aria-expanded="false">${esc(fmt(T("gAndMore"), { n: rest }))}</button>` : "";
            html += `<div class="lrn-fc-chips">${chips}${more}</div>`;
        }
        if (card.if_changed) {
            html += `<p class="lrn-fc-if">${esc(card.if_changed)}</p>`;
        }
        out.push({ key: "changes", html });
    }
    // Where it comes from: how the value is filled — unless that sentence is
    // already the card's lead (a worked-out field without plain words) — and
    // the values its source field can hold.
    const filled = card.filled_by && card.filled_by !== card.plain && !(card.derived && !card.plain) ? card.filled_by : "";
    const src = (card.source_values || []).map((v) => `<span class="lrn-fc-chip src">${esc(v.label)}</span>`).join("");
    if (filled || src) {
        out.push({ key: "where", html: `${filled ? `<p class="lrn-fc-where">${esc(filled)}</p>` : ""}${src ? `<div class="lrn-fc-chips">${src}</div>` : ""}` });
    }
    if (card.note) {
        const kind = NOTE_HEAD[card.note_kind] ? card.note_kind : "know";
        out.push({ key: "note", kind, label: T(NOTE_HEAD[kind]),
                   html: `<div class="lrn-fc-note k-${kind}">${ic(NOTE_ICON[kind])}<span>${esc(card.note)}</span></div>` });
    }
    for (const t of out) {
        t.label = t.label || T(TAB_LABEL[t.key]);
    }
    return out;
}

/**
 * The tab strip and its panes. The first tab is open; the others are drawn
 * hidden so switching is a DOM toggle (field_info.js `selectTab`) and the
 * Fields row keeps its markup (ledger C1). One tab: its heading, no strip.
 */
function tabsHTML(card, tabs, idp) {
    if (!tabs.length) {
        return "";
    }
    if (tabs.length === 1) {
        const t = tabs[0];
        return `<div class="lrn-fc-one" data-fcpane="${t.key}"><div class="lrn-fc-l">${esc(t.label)}</div>${t.html}</div>`;
    }
    const id = (k) => `${idp}-${String(card.key || "").replace(/[^\w-]/g, "")}-${k}`;
    const strip = tabs.map((t, i) => `<button type="button" role="tab" class="lrn-fc-tab${i ? "" : " on"}" data-fctab="${t.key}"
        id="${id(t.key)}-t" aria-controls="${id(t.key)}" aria-selected="${i ? "false" : "true"}" tabindex="${i ? "-1" : "0"}">${esc(t.label)}</button>`).join("");
    const panes = tabs.map((t, i) => `<div class="lrn-fc-pane" role="tabpanel" data-fcpane="${t.key}" id="${id(t.key)}"
        aria-labelledby="${id(t.key)}-t"${i ? " hidden" : ""}>${t.html}</div>`).join("");
    return `<div class="lrn-fc-tabs" role="tablist">${strip}</div>${panes}`;
}

/**
 * One field's card — the floating card at the label AND the expanded row in
 * the PayAI Fields card (one renderer, so the two can never disagree).
 *   opts.floating  the floating card: Keep open + Close in the head, Ask PayAI
 *                  in the actions (`footer` is the older name of the same)
 *   opts.pinned    the card is kept open (the pin is pressed)
 *   opts.watch     a walkthrough step points at this field: Show me plays it
 *   opts.show      the field is on the page: Show me scrolls to it and pulses
 *   opts.canFill   "Use the example" can set the field's box safely
 *   opts.nav       {prev, next}: the docked help panel's Previous / Next field
 *   opts.idp       a prefix for the tabs' ids (two copies may be on a page)
 */
export function fieldCardHTML(card, opts = {}) {
    if (!card) {
        return "";
    }
    const floating = !!(opts.floating || opts.footer);
    const key = esc(card.key);
    let head = `<b class="lrn-fc-name">${esc(card.column)}</b>`;
    if (floating) {
        const pin = T("fhKeepOpen");
        head += `<span class="lrn-fc-hx">
            <button type="button" class="lrn-fc-icon lrn-fc-pin${opts.pinned ? " on" : ""}" data-fc="pin" data-key="${key}"
                aria-pressed="${opts.pinned ? "true" : "false"}" aria-label="${esc(pin)}" title="${esc(pin)}">${ic("pin")}</button>
            <button type="button" class="lrn-fc-icon lrn-fc-x" data-fc="close" aria-label="${esc(T("close"))}" title="${esc(T("close"))}">${ic("x")}</button></span>`;
    }
    const parts = [`<div class="lrn-fc-h">${head}</div>`];
    if (card.plain) {
        parts.push(`<div class="lrn-fc-plain">${paras(card.plain, "lrn-fc-p")}</div>`);
    } else if (leadOf(card)) {
        parts.push(`<p class="lrn-fc-help">${esc(leadOf(card))}</p>`);
    }
    if (card.example) {
        parts.push(`<div class="lrn-fc-eg">${ic("lightbulb")}<div><b>${esc(T("fhExample"))}</b>${paras(card.example, "lrn-fc-egp")}</div></div>`);
    }
    parts.push(tabsHTML(card, fieldTabs(card), opts.idp || "lrnfc"));
    if (opts.nav && (opts.nav.prev || opts.nav.next)) {
        parts.push(`<div class="lrn-fc-nav">
            <button type="button" class="lrn-btn sm ghost" data-fc="prev" data-key="${key}"${opts.nav.prev ? "" : " disabled"}>${ic("chevron-left")}${esc(T("fhPrev"))}</button>
            <button type="button" class="lrn-btn sm ghost" data-fc="next" data-key="${key}"${opts.nav.next ? "" : " disabled"}>${esc(T("fhNext"))}${ic("chevron-right")}</button></div>`);
    }
    const foot = [];
    if (opts.canFill && card.fill) {
        foot.push(`<button type="button" class="lrn-btn sm pri" data-fc="fill" data-key="${key}">${ic("pencil")}${esc(T("fhUseExample"))}</button>`);
    }
    if (opts.watch) {
        foot.push(`<button type="button" class="lrn-btn sm" data-fc="watch" data-key="${key}">${ic("play")}${esc(T("fhShowMe"))}</button>`);
    } else if (opts.show) {
        foot.push(`<button type="button" class="lrn-btn sm" data-fc="show" data-key="${key}">${ic("crosshair")}${esc(T("fhShowMe"))}</button>`);
    }
    if (floating) {
        foot.push(`<button type="button" class="lrn-btn sm" data-fc="guide" data-key="${key}" title="${esc(T("gOpenInGuide"))}">${ic("sparkles")}${esc(T("fhAskPayai"))}</button>`);
    }
    foot.push(`<span class="lrn-fb" role="group" aria-label="${esc(T("gHelpful"))}">
        <button type="button" class="lrn-fbbtn" data-fc="up" data-key="${key}" aria-label="${esc(T("gHelpfulYes"))}" title="${esc(T("gHelpfulYes"))}">${ic("thumbs-up")}</button>
        <button type="button" class="lrn-fbbtn" data-fc="down" data-key="${key}" aria-label="${esc(T("gHelpfulNo"))}" title="${esc(T("gHelpfulNo"))}">${ic("thumbs-down")}</button></span>`);
    parts.push(`<div class="lrn-fc-foot">${foot.join("")}</div>`);
    return parts.join("");
}

/** The one line under a box while it is being typed in (S5): the bulb,
 *  "Example: …" and "What is this?" (opens the card for that field). "" when
 *  the field has no one-line example (never a cut-down long one). */
export function egLineHTML(card) {
    if (!card || !card.example_short) {
        return "";
    }
    return `${ic("lightbulb")}<span><em>${esc(T("fhExample"))}:</em>${SP}${esc(card.example_short)}${SP}<button type="button" class="lrn-egmore" data-fceg="${esc(card.key)}">${esc(T("fhWhatIsThis"))}</button></span>`;
}

// ------------------------------------------------------------ the Ask chips
/** The name a question uses for a field: its column, unless the column is a
 *  state phrase that shares no word with the field's own label ("Waiting for
 *  a decision" is the Status field) — then the label. */
function askName(card) {
    const words = (s) => new Set(String(s || "").toLowerCase().split(/\s+/).filter(Boolean));
    const col = words(card.column);
    const label = words(card.label);
    const shared = [...col].some((w) => label.has(w));
    return card.label && !shared ? card.label : card.column;
}

/** Two questions built from the Guide for the opening card's chips:
 *  "What reads the pay role?" (the field most things read) and "Why does
 *  <first row that needs an answer> need my answer?". Each {text}. */
export function askChips(g) {
    const out = [];
    if (!g) {
        return out;
    }
    const fields = (g.fields || []).filter((f) => (f.used_by || []).length);
    const top = fields.slice().sort((a, b) => (b.used_by.length - a.used_by.length))[0];
    if (top && top.column) {
        const vi = String(g.lang || "").startsWith("vi");
        const name = askName(top);
        out.push({ text: fmt(T("gAskReads"), { field: vi ? name : name.toLowerCase() }) });
    }
    const need = ((g.right_now || {}).items || []).find((i) => i.key === "needs_answer" && (i.names || []).length);
    if (need) {
        out.push({ text: fmt(T("gAskWhy"), { name: need.names[0] }) });
    }
    return out;
}
