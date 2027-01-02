/** @odoo-module **/
/* =============================================================================
   The practice shell — a replica of the Pay Run screens, drawn from the fixture.

   It is a REPLICA, not the product: there is no server behind it, so it is
   structurally incapable of computing a run, approving a payslip or committing
   an import. The banner is the last line of defence rather than the only one.

   Every control the content points at carries data-coach="…" — the SAME anchor
   keys the real templates carry, so a lesson step, a mission target and a Coach
   answer address a control by one name whichever surface it is on. That is the
   whole reason the replica is worth building: the vocabulary a learner acquires
   here is the vocabulary the Coach uses on the live screen tomorrow.

   Anchors that exist only here — the arithmetic breakdown, the lifecycle
   stepper, the replica's own navigation — are named `rep-*` and registered as
   kind "practice", so the gap is visible: the Coach must never claim to point
   at one of these on a live screen.

   Screen prose is inline B("en","vi") on purpose. These strings must mirror
   what the PRODUCT says in Vietnamese; putting them in the module's .po would
   hand a translator wording they do not own, and the two would diverge at the
   first product rename.
   ========================================================================== */
import { B, CASE, EMP, EN, FNB, INPUT_ANCHORS, LATER, MENU, POLICY, PRACTICE, ROUTE, RUN, STATUS_LABELS,
         SUB_SCREENS, TAX } from "./fixture";
import { esc, ic, initial, tx, T, N, M, P, SP} from "./runtime";
import { calcHTML, pipeHTML } from "./visuals";

/* Which screen the shell is showing. The Coach grounds on this. */
export let CURRENT_SCREEN = null;

/* Separators live here rather than inside a template interpolation. A quoted
   string CONCATENATED inside `${…}` makes rjsmin lose track of the enclosing
   literal and strip whitespace from the rest of it — the same hazard the
   `approved` line in payslips() is written out of line to avoid. */
const DOT = " · ";
const DASH = " – ";
const ARROW = " → ";
const SLASH = " / ";

/* A formula component's kind decides its chip colour and its label. The Studio
   colours them the same way, which is what makes a formula readable at a
   glance: red is money leaving, green is money arriving, amber is a subtotal. */
const CHIP_TONE = { input: "b", earning: "ok", deduction: "danger", total: "a",
                   param: "", op: "" };
const KIND_LABEL = {
    input: B("Input", "Đầu vào"),
    earning: B("Earning", "Thu nhập"),
    deduction: B("Deduction", "Khấu trừ"),
    total: B("Total", "Tổng"),
    // The parameter constants. Drawn last and drawn plainly, because they are
    // not lines on a payslip — they are the NUMBERS the lines are priced from,
    // and they are the answer to "where does a rate actually live".
    param: B("Parameter", "Tham số"),
};

/* An attribute, held as a constant rather than written inline. A quoted string
   inside a `${…}` makes rjsmin lose track of the enclosing template literal and
   strip whitespace from the rest of it — the hazard runtime.js documents and
   test_assets::test_01c enforces — so a conditional attribute is built here and
   interpolated as a bare identifier. */
const ATTR_IMPMATCH = 'data-coach="rep-impmatch"';
/* People › Employees has a Contracts button that opens every contract
   (commit c9e5f2ee4); in the sandbox it opens the Contracts replica. */
const ATTR_CONTRACTS = 'data-nav="contracts"';

/* A formula configuration's stages (pb_hr_payroll_formula formula_config.py
   :529-535), in the order the Studio's main button moves it. */
const STAGE = {
    draft: B("Draft", "Nháp"),
    testing: B("Testing", "Đang thử nghiệm"),
    validated: B("Validated", "Đã xác thực"),
    active: B("Active", "Đang hoạt động"),
};

/* ------------------------------------------------------------------- helpers */

/** A real <input>, drawn ONLY at an anchor the fixture declares.
 *
 *  The guard is not politeness: `INPUT_ANCHORS` is the table the generator
 *  validates input steps against and the table `input_match.js` reads the
 *  comparison rule from, so a field drawn outside it would be a field the
 *  engine has no rule for and the author cannot point a step at. Drawing
 *  nothing is the honest failure — a step that cannot find its field degrades
 *  to a centred card, which says something, where a field with no entry would
 *  silently never match.
 */
function inputRow(anchor, label, placeholder) {
    if (!INPUT_ANCHORS[anchor]) {
        return "";
    }
    // A <label> WRAPPING THE FIELD, not a <div>. One of the two call sites is
    // inside a `<span>` — the import wizard's error row — and a div there is
    // invalid nesting that the parser fixes by closing the span early, which
    // moves the field out of the row it belongs to. Label and span are both
    // phrasing content, so this form is valid in either place, and wrapping
    // the input gives the field its accessible name without a second
    // attribute that can drift from the visible text.
    return `<label class="lrn-inputrow">
        <span class="lrn-flabel">${esc(tx(label))}</span>
        <input class="lrn-in" type="text" autocomplete="off" value=""
               data-coach="${esc(anchor)}" placeholder="${esc(tx(placeholder))}"/>
    </label>`;
}

export function statusChip(kind, key) {
    const s = (STATUS_LABELS[kind] || {})[key];
    return s
        ? `<span class="lrn-chip ${s.t}">${esc(tx(s.l))}</span>`
        : `<span class="lrn-chip">${esc(key)}</span>`;
}


/* --------------------------------------------------------------- row renderers
   These read PRACTICE and CASE, never their own literals — which is what makes
   the fixture the single place to edit when the product changes. */
function kpiTile(icon, tone, value, label) {
    return `<div class="lrn-kpi ${tone}">
        <div class="lrn-kt">${ic(icon)}<span>${esc(tx(label))}</span></div>
        <div class="lrn-kv">${esc(value)}</div>
    </div>`;
}

/* The numbered step buttons the Runs, Payslips and Import lenses share
   (pb_import_kit's "numbered steps"): 01 Draft · 02 Waiting for approval …,
   each with its count and an optional amber flag. */
function stepButtons(steps, noun) {
    return steps.map((s, i) => {
        const num = String(i + 1).padStart(2, "0");
        const count = N(s.count) + SP + tx(noun);
        return `<button class="lrn-stepbtn ${s.on ? "on" : ""}" aria-pressed="${!!s.on}">
            <span class="lrn-stepnum">${num}</span>
            <span class="lrn-steplab">${esc(tx(s.label))}</span>
            <span class="lrn-stepcount">${esc(count)}</span>
            ${s.flag ? `<span class="lrn-stepflag">${ic("alert-triangle")}${esc(tx(s.flag))}</span>` : ""}
        </button>`;
    }).join("");
}

/* A division's two-letter tile, as the board draws it (payruns.js
   `monogram`): first letters of two words, else first letter + first
   consonant after it ("F&B" → FB, "Retail — Hà Nội" → RH). */
function monoOf(label) {
    const src = String(label || "").replace(/[^\p{L}\s]/gu, " ").trim();
    const w = src.split(/\s+/).filter(Boolean);
    if (w.length >= 2) return (w[0][0] + w[1][0]).toUpperCase();
    if (!src) return "PR";
    const rest = src.slice(1).replace(/[aeiouAEIOU]/g, "");
    return (src[0] + (rest[0] || src[1] || "")).toUpperCase();
}

/* One pay run on the Runs board, drawn as payruns.xml draws it after the
   PAYRUN BOARD redesign (pb_payruns.Card): the division tile, the name and
   period, NET as the one figure with people and gross under it, the route
   while it waits, the sent-back note when it came back, the delivery rail
   once it is Done, and ONLY the actions its state offers (the rest behind ⋯). */
function runCard(row) {
    const step = row.col === "approval_pending" ? ROUTE.steps[row.step] : null;
    const head = `<div class="lrn-khead"><span class="lrn-kmono">${esc(monoOf(tx(row.division)))}</span>
        <span><b>${esc(tx(row.name))}</b><br><span class="lrn-kper">${esc(tx(row.period || RUN.period))}</span></span></div>`;
    const money = `<div class="lrn-knet"><span>${esc(tx(B("Net pay", "Thực nhận")))}</span><b class="lrn-money">${esc(M(row.net))}</b></div>
        <div class="lrn-rksub">${esc(N(row.employees))}${SP}${esc(tx(B("people", "người")))}${SP}·${SP}${
            esc(tx(B("gross", "tổng thu nhập")))}${SP}${esc(M(row.gross))}</div>`;
    const route = step
        ? `<div class="lrn-kroute" data-coach="pk-route">${ic("git-branch")}<span><b>${
            esc(tx(B("Sign-off", "Ký duyệt")))}${SP}${row.step + 1}${SP}${esc(tx(B("of", "/")))}${SP}${ROUTE.steps.length}${SP}·${SP}${
            esc(tx(step.title))}</b><br>${step.you
                ? `<b class="lrn-kyou">${esc(tx(B("Waiting on you", "Đang chờ bạn")))}</b>`
                : `${esc(tx(B("With", "Đang ở")))}${SP}<b>${esc(step.who)}</b>`}</span></div>`
        : "";
    /* NAV P3b — the checklist (pb_payruns `pk-checks`): one line per open
       thing, each with its owner chip (`pk-owner`); "Ready to send in" on a
       draft with nothing in its way. The attendance line is advice only. */
    const owner = (who) => `<span class="lrn-tabn" data-coach="pk-owner" title="${esc(who)}">${esc(who)}</span>`;
    const lines = (row.checks || []).map((c) => {
        if (c.key === "sent_back" && row.sentBack) {
            return `<div class="lrn-kback">${ic("undo")}<span><b>${esc(tx(B("Sent back by", "Trả lại bởi")))}${
                SP}${esc(row.sentBack.by)}</b>${SP}— ${esc(tx(row.sentBack.note))}${SP}${owner(c.owner)}</span></div>`;
        }
        const tip = c.advisory ? ` title="${esc(tx(B("Advice only. It does not stop the run from being sent in.",
            "Chỉ là lời khuyên. Không chặn việc gửi đợt lương.")))}"` : "";
        return `<div class="lrn-kback"${tip}>${ic(c.key === "close_week" ? "lock" : "alert-triangle")}<span>${
            esc(tx(c.text))}${SP}${owner(c.owner)}</span></div>`;
    });
    if (row.ready) {
        lines.push(`<div class="lrn-kroute">${ic("check-circle")}<b>${esc(tx(B("Ready to send in", "Sẵn sàng gửi duyệt")))}</b></div>`);
    }
    const back = lines.length
        ? `<div data-coach="pk-checks">${lines.join("")}</div>`
        : row.sentBack
            ? `<div class="lrn-kback">${ic("undo")}<span><b>${esc(tx(B("Sent back by", "Trả lại bởi")))}${
                SP}${esc(row.sentBack.by)}</b>${SP}— ${esc(tx(row.sentBack.note))}</span></div>`
            : "";
    let deliv = "";
    if (row.col === "done") {
        const steps = [[B("Approved", "Đã duyệt"), true], [B("Bank file", "Tệp ngân hàng"), !!row.paid],
                       [B("Paid", "Đã chi trả"), !!row.paid], [B("Payslips", "Phiếu lương"), !!row.paid],
                       [B("Journals", "Bút toán"), false]];
        const next = steps.findIndex((x, i) => !x[1] && i < 4);
        const status = row.paid
            ? `${esc(tx(B("Paid", "Đã chi trả")))}${SP}${esc(tx(row.paidOn))}${SP}·${SP}${esc(N(row.employees))}${SP}${esc(tx(B("payslips sent", "phiếu lương đã gửi")))}`
            : esc(tx(B("Approved · not paid yet", "Đã duyệt · chưa chi trả")));
        deliv = `<div class="lrn-kdeliv"><div class="segs">${steps.map((x, i) => `<i class="${x[1] ? "d" : i === next ? "n" : ""}"></i>`).join("")}</div>
            <div class="ls">${steps.map((x, i) => `<span class="${x[1] ? "d" : i === next ? "n" : ""}">${esc(tx(x[0]))}</span>`).join("")}</div>
            <div class="st ${row.paid ? "ok" : ""}">${row.paid ? ic("check-circle") : ""}${status}</div></div>`;
    }
    const more = `<button class="lrn-btn sm ghost more" aria-label="${esc(tx(B("More actions", "Thao tác khác")))}">⋯</button>`;
    let acts = "";
    if (row.col === "done") {
        acts = row.paid
            ? `<button class="lrn-btn sm ghost">${esc(tx(B("Report", "Báo cáo")))}</button>
               <button class="lrn-btn sm ghost">${esc(tx(B("Excel", "Excel")))}</button>${more}`
            : `<button class="lrn-btn sm pri">${esc(tx(B("Pay & Deliver", "Chi trả & gửi phiếu")))}</button>${more}`;
    } else if (row.col === "draft") {
        acts = `<button class="lrn-btn sm pri">${ic("send")}${esc(T("submitReview"))}</button>
                <button class="lrn-btn sm ghost danger">${esc(T("reject"))}</button>${more}`;
    } else if (step && step.you) {
        acts = `<button class="lrn-btn sm pri">${ic("inbox")}${esc(tx(B("Open the approval", "Mở phê duyệt")))}</button>${more}`;
    } else if (step) {
        acts = `<span class="lrn-kwith">${ic("clock")}${esc(tx(B("With", "Đang ở")))}${SP}${esc(step.who)}</span>${more}`;
    }
    return `<div class="lrn-kcard" data-coach="pk-card">
        ${head}${money}${back}${route}${deliv}
        <div class="lrn-kacts" data-coach="pk-card-actions">${acts}</div>
    </div>`;
}

/* The route dots on a request card, exactly as the inbox draws them: done ·
   current · next, joined by a line (pb_approval_config inbox.xml:175-181). */
const RLINE = '<span class="lrn-rline"></span>';
function routeDots(steps, at) {
    return steps.map((s, i) => {
        const cls = i < at ? "done" : i === at ? "current" : "next";
        const title = tx(s.title || s);
        const joint = i ? RLINE : "";
        const tick = i < at ? ic("check") : "";
        return `${joint}<span class="lrn-rdot ${cls}" title="${esc(title)}">${tick}<span>${esc(title)}</span></span>`;
    }).join("");
}

/* LEARN REFRESH step 5 — the ledger as pb_payrun_ledgers draws it inside the
   Pay Run hub (ledger.xml): the tab strip (Adjust only — Settle has one tab
   and the product never draws a strip of one), a quiet counts line with the
   money figures beside it, the step strip (Full & Final), the filters, the
   rows with their metrics, and the drawer a row opens — drawn open beside the
   rows, because a lesson reads it. Every anchor is the product's own. */
const LEDGER_TABS = [
    { key: "retro", icon: "rotate-ccw", label: B("Retro", "Hồi tố") },
    { key: "proration", icon: "calculator", label: B("Proration", "Phân bổ theo tỷ lệ") },
];
const ATTR_LG_ROWACT = 'data-coach="lg-rowact"';

function ledgerVal(v) {
    if (typeof v === "number") {
        return v < 0 ? "−" + M(-v) : M(v);
    }
    return tx(v);
}

function ledgerHTML(key) {
    const d = PRACTICE.ledgers[key];
    if (!d) {
        return "";
    }
    const tabs = d.tab
        ? `<div class="lrn-tabs lrn-lgtabs" data-coach="lg-tabs">${LEDGER_TABS.map((t) => `
            <button aria-selected="${t.key === d.tab}" ${t.key === d.tab ? "" : navAttr(t.key)}
                >${ic(t.icon)}${esc(tx(t.label))}</button>`).join("")}
            <span class="lrn-sub2">${esc(tx(d.subtitle))}</span></div>`
        : "";
    const money = d.money.map((k) => kpiTile(k.icon, "", M(k.v), k.label)).join("");
    const steps = d.steps
        ? `<div data-coach="lg-steps"><div class="lrn-steps">${stepButtons(
            d.steps.map((x) => ({ label: x.label, count: x.count })), B("", ""))}</div></div>`
        : "";
    // FILTER W6 (2026-10-31): the facet chips and date chips became the
    // shared filter panel — view tabs, a Filters button that opens the left
    // panel (the facets live there now, with a count beside every value),
    // the search. Same anchor on all three ledgers.
    const views = (LEDGER_VIEWS[key] || []).map((v, i) =>
        `<span class="lrn-chip ${i === 0 ? "b" : ""}">${esc(tx(v))}</span>`).join("");
    const facetNames = d.facets.map((f) => tx(f.label)).join(" · ");
    let actDone = false;
    const rows = d.rows.map((r) => {
        const vals = d.metrics.length === 1 ? [r.earnings - r.deductions] : [r.old, r.new, r.v];
        const metrics = d.metrics.map((m, i) => `<span class="lrn-lgm"><b class="lrn-money">${
            esc(M(vals[i]))}</b><i>${esc(tx(m))}</i></span>`).join("");
        let act = "";
        let flagChip = "";
        if (r.check) {
            // LEARN REFRESH step 6 — worked out by the load, waiting for a person
            flagChip = `<span class="lrn-chip a">${esc(tx(EN_READY_CHECK))}</span>`;
            act = `<span class="lrn-lgact" ${actDone ? "" : ATTR_LG_ROWACT}><button class="lrn-btn sm ghost">${
                ic("send")}${esc(tx(EN_SEND_APPROVAL))}</button></span>`;
            actDone = true;
        } else if (r.download) {
            act = `<span class="lrn-lgact" ${actDone ? "" : ATTR_LG_ROWACT}><button class="lrn-btn sm ghost">${
                ic("download")}${esc(tx(EN_DOWNLOAD))}</button></span>`;
            actDone = true;
        }
        return `
            <div class="lrn-row">
                <span class="lrn-avatar">${esc(initial(r.title))}</span>
                <span><span class="lrn-nm">${esc(r.title)}${SP}<span class="lrn-faint">${esc(r.code)}</span></span><br>
                    <span class="lrn-sub2">${esc(tx(r.sub))}</span></span>
                <span class="lrn-rr"><span class="lrn-chip">${esc(tx(r.badge))}</span>${flagChip}${metrics}${act}</span>
            </div>`;
    }).join("");
    const drawer = d.drawer.sections.map((sec) => `
        <span class="lrn-clabel">${esc(tx(sec.label))}</span>
        ${sec.fields.map(([k, v]) => `<div class="lrn-kv2"><span>${esc(tx(k))}</span><b>${esc(ledgerVal(v))}</b></div>`).join("")}`).join("");
    const foot = d.steps ? "" : `<div class="lrn-foot2"><span class="lrn-sub2">${esc(tx(B("Showing", "Đang hiển thị")))}${
        SP}${N(d.rows.length)}${SP}/${SP}${N(d.rows.length)}</span></div>`;

    return `
        ${tabs}
        <div data-coach="lg-kpis">${quietNums(d.counts, "")}
            <div class="lrn-grid g3">${money}</div></div>
        ${steps}
        <div class="lrn-panel lrn-lgfilters">
            <div class="lrn-strip" data-coach="lg-facets">${views}
                <span class="lrn-chip" title="${esc(facetNames)}">${ic("sliders")}${esc(tx(B("Filters", "Bộ lọc")))}</span>
                <span class="lrn-chip">${ic("search")}${esc(tx(key === "fullfinal"
                    ? B("Search employee, ID, department…", "Tìm nhân viên, mã, phòng ban…")
                    : B("Search employee or component…", "Tìm nhân viên hoặc thành phần…")))}</span>
            </div>
        </div>
        <div class="lrn-ywf">
            <div class="lrn-ywfmain">
                <div class="lrn-rows" data-coach="lg-rows">${rows}</div>
                ${foot}
            </div>
            <aside class="lrn-panel lrn-ydock" data-coach="lg-drawer">
                <h3>${esc(d.drawer.title)}</h3>
                <span class="lrn-sub2">${esc(tx(d.drawer.sub))}</span>
                ${drawer}
            </aside>
        </div>`;
}
// The first view tabs of each ledger's filter panel (pb_payrun_ledgers
// `_pbf_builtin_views`), in the same words.
const LEDGER_VIEWS = {
    fullfinal: [B("All settlements", "Tất cả quyết toán"), B("Ready to check", "Cần kiểm tra"),
                B("Waiting on me", "Đang chờ tôi"), B("Manual", "Thủ công")],
    proration: [B("All lines", "Tất cả các dòng"), B("Posted this month", "Đã ghi sổ tháng này"),
                B("Still draft", "Còn nháp")],
    retro: [B("All adjustments", "Tất cả điều chỉnh"), B("Posted this month", "Đã ghi sổ tháng này"),
            B("Still draft", "Còn nháp"), B("Cancelled", "Đã hủy")],
};
const EN_DOWNLOAD = B("Download", "Tải xuống");
const EN_READY_CHECK = B("Ready to check", "Cần kiểm tra");
const EN_SEND_APPROVAL = B("Send for approval", "Gửi duyệt");

/* ------------------------------------------- the practice Add employee screen
   DRAWN INLINE, UNDER THE ROSTER, AND SAID SO ON THE CARD.

   NEWHIRE P5a. The product's Add employee is a guided screen of its own
   (pb_new_hire): a rail of seven steps — three required, three already filled
   in with the company's usual answers, and Check and add — with the step in
   the middle and the record so far on the right. The replica cannot open a
   second screen: a screen is one zero-argument function with no state behind
   it, so a screen that appears and disappears would have no sidebar leaf, no
   action tag and nothing for the Coach to resolve it by. Drawing it inline is
   the honest version of the same lesson, and the panel's own heading says
   which of the two you are looking at — the same ruling as `rep-pipeline`.

   It draws what the lesson walks: the rail's seven names in the product's
   words, the three required steps' one decisive field each (Full name, Team,
   Monthly wage) and Check and add's Send. Nothing here sends anything. What the
   learner rehearses is the ORDER — name, team, wage, Send — and the fact that
   a person on the roster is still not a person who can be paid. */
function newEmployeeHTML() {
    const rail = [
        [B("Who is joining", "Ai sắp vào làm"), "req"],
        [B("Role and place", "Vị trí và nơi làm việc"), "req"],
        [B("Contract and pay", "Hợp đồng và lương"), "req"],
        [B("Schedule and time off", "Lịch làm và nghỉ phép"), "set"],
        [B("Details and documents", "Thông tin và giấy tờ"), "set"],
        [B("Welcome and first day", "Chào đón và ngày đầu"), "set"],
        [B("Check and add", "Kiểm tra và thêm"), "end"],
    ].map(([name, kind], i) => `<span class="lrn-chip ${kind === "req" ? "b" : ""}">${esc(N(i + 1))}${SP}${esc(tx(name))}</span>`).join("");
    const step = (n, name) => `<span class="lrn-clabel">${esc(tx(B("Step", "Bước")))}${SP}${esc(N(n))}${DOT}${esc(tx(name))}</span>`;
    return `
        <div class="lrn-panel">
            <h3>${ic("user-plus")}${esc(tx(B(
                "Add employee — practice copy. Send writes nothing.",
                "Thêm nhân viên — bản thực hành. Nút Gửi không ghi gì.")))}</h3>
            <p class="lrn-note">${esc(tx(B(
                "In Payobook this opens as its own screen of seven steps. Here the three required steps and Check and add sit under the roster, so you can read both at once.",
                "Trong Payobook, phần này mở ra thành một màn hình riêng gồm bảy bước. Ở đây ba bước bắt buộc và bước Kiểm tra và thêm nằm ngay dưới danh sách để bạn đọc được cả hai cùng lúc.")))}</p>
            <div class="lrn-strip">${rail}</div>
            <p class="lrn-note">${esc(tx(B(
                "Steps 1 to 3 are required. Steps 4 to 6 already hold your company's usual answers.",
                "Bước 1 đến 3 là bắt buộc. Bước 4 đến 6 đã có sẵn câu trả lời thường dùng của công ty bạn.")))}</p>
            ${step(1, B("Who is joining", "Ai sắp vào làm"))}
            ${inputRow("rep-newemp-name",
                       B("Full name", "Họ và tên"),
                       B("Type the person's full name", "Nhập họ và tên của người đó"))}
            ${step(2, B("Role and place", "Vị trí và nơi làm việc"))}
            <label class="lrn-flabel">${esc(tx(B("Country of work", "Quốc gia làm việc")))}</label>
            <select class="lrn-in" disabled="disabled">
                <option>${esc(tx(B("Vietnam", "Việt Nam")))}</option>
            </select>
            <label class="lrn-flabel">${esc(tx(B("Team", "Nhóm")))}</label>
            <select class="lrn-in" data-coach="rep-newemp-team">
                <option>${esc(tx(RUN.division))}</option>
                <option>F&amp;B</option>
                <option>${esc(tx(B("IT Services", "Dịch vụ CNTT")))}</option>
            </select>
            <!-- PSCHEME P3: as the live step 2, the Country of work fills in the
                 person's OWN pay scheme ("What this decides" > Pay scheme); the
                 team is where they work, its usual scheme only a starting point. -->
            <label class="lrn-flabel">${esc(tx(B("Pay scheme", "Chương trình lương")))}</label>
            <div class="lrn-strip">
                <span class="lrn-chip b">${ic("banknote")}${esc(RUN.scheme)}${DOT}${esc(tx(B("Usual", "Thường dùng")))}</span>
            </div>
            <p class="lrn-note">${esc(tx(B(
                "Filled in from the Country of work. This person's own pay scheme; you can pick another pay scheme of Vietnam.",
                "Điền sẵn từ quốc gia làm việc. Đây là chương trình lương riêng của người này; bạn có thể chọn một chương trình lương khác của Việt Nam.")))}${DOT}${esc(tx(B(
                "Paid in ₫, the money of the country of work", "Trả bằng ₫, đồng tiền của quốc gia làm việc")))}</p>
            ${step(3, B("Contract and pay", "Hợp đồng và lương"))}
            <section class="lrn-panel" data-example-wage="9500000">
                <h3>${ic("banknote")}${esc(tx(B("What you agree", "Mức lương thỏa thuận")))}</h3>
                ${inputRow("rep-newemp-wage", B("Monthly wage, ₫", "Lương tháng, ₫"),
                           B("For example 9,500,000", "Ví dụ 9.500.000"))}
                <h3>${esc(tx(B("A month's pay, worked out", "Chi tiết lương một tháng")))}</h3>
                <p class="lrn-note" data-wage-prompt>${esc(tx(B(
                    "Type 9,500,000 to see this practice month.",
                    "Nhập 9.500.000 để xem tháng lương trong bài thực hành.")))}</p>
                <div data-wage-month hidden>
                    ${[
                        [B("Basic wage", "Lương cơ bản"), 9500000],
                        [B("Lunch allowance", "Phụ cấp ăn trưa"), 730000],
                        [B("Gross pay", "Tổng lương trước khấu trừ"), 10230000],
                        [B("Total deductions", "Tổng khấu trừ"), 997500],
                        [B("Take-home", "Thực nhận"), 9232500],
                    ].map(([label, value]) => `<div class="lrn-kv2"><span>${esc(tx(label))}</span> <b>${esc(M(value))}</b></div>`).join("")}
                </div>
            </section>
            ${step(7, B("Check and add", "Kiểm tra và thêm"))}
            <div class="lrn-strip">
                <button class="lrn-btn pri" data-coach="rep-newemp-send">${ic("send")}${
                    esc(tx(B("Send for approval", "Gửi duyệt")))}</button>
            </div>
            <!-- WHAT PAYOBOOK DOES, said as what Payobook does. Nothing here is
                 sent and the roster never grows: a replica may show less than
                 the product; it may not promise more. -->
            <p class="lrn-note">${esc(tx(B(
                "In Payobook a second person approves the hire where your company asks for it. The person then joins the roster above, and is still not payroll-ready until their bank details are approved.",
                "Trong Payobook, một người thứ hai sẽ duyệt người mới nếu công ty bạn yêu cầu. Sau đó người này xuất hiện trong danh sách ở trên, và vẫn chưa sẵn sàng tính lương cho đến khi thông tin ngân hàng của họ được duyệt.")))}</p>
        </div>`;
}

/* -------------------------------------------------------------------- screens */
export const SCREENS = {
    /* ------------------------------------------------------ Home › Pulse
       HOME P3. Drawn as pb_dashboard.xml draws the new Home INSIDE the Home
       hub (embedded: no company line): the hero with its headline, sentence,
       five steps and ONE solid button; the 12-month chart that is the month
       picker (three months here) with the four figures under it; and the Pay
       schemes card. The anchors are the product's own (dash-hero,
       dash-runpayroll, dash-period, dash-kpis, dash-formula). A replica may
       show less than the product: no Needs you line, no steps card, no
       People / pay runs / Hiring cards, and the figure this fixture cannot
       derive reads "—" as the product does. */
    dashboard() {
        const p = PRACTICE.pulse;
        const dec = tx(B(".", ","));
        const cm = (n) => (n / 1e6).toFixed(1).replace(".", dec) + SP + tx(B("M", "triệu")) + " ₫";
        const steps = [
            [B("Set up", "Thiết lập"), "done"], [B("Prepare", "Chuẩn bị"), "now"],
            [B("Approve", "Phê duyệt"), "todo"], [B("Pay", "Chi trả"), "todo"],
            [B("Deliver payslips", "Gửi phiếu lương"), "todo"],
        ].map(([label, st], i) => `<li class="lrn-hjn ${st}"><span>${st === "done" ? ic("check") : i + 1}</span>${esc(tx(label))}</li>`).join("");
        const max = Math.max(...p.chart.map((m) => m.net));
        const ref = Math.max(...p.chart.filter((m) => !m.inprogress).map((m) => m.net));
        const cols = p.chart.map((m) => {
            const h = Math.round(m.net / max * 100);
            const ghost = m.inprogress ? `<i class="lrn-hghost" style="height:${Math.round(Math.max(ref, m.net) / max * 100)}%"></i>` : "";
            const top = m.inprogress ? tx(B("In progress", "Đang thực hiện")) : m.latest ? tx(B("Latest", "Gần nhất")) : "";
            return `<button class="lrn-hcol ${m.latest ? "on" : ""}" aria-pressed="${!!m.latest}">
                <span class="lrn-htop">${esc(top)}</span>
                <span class="lrn-hbar">${ghost}<i style="height:${h}%"></i></span>
                <b>${esc(tx(m.m))}</b><span class="lrn-mcount">${esc(cm(m.net))}</span>
            </button>`;
        }).join("");
        const f = p.figures;
        const fig = (label, value) => `<div class="lrn-kpi"><div class="lrn-kt"><span>${esc(tx(label))}</span></div><div class="lrn-kv">${esc(value)}</div></div>`;
        const sentence = tx(B("The ", "Đợt ")) + tx(p.waiting.division) + tx(B(" run (", " (")) + N(p.waiting.people) + SP
            + tx(B("people) is waiting for approval, and the ", "người) đang chờ phê duyệt, và đợt ")) + tx(p.preparing)
            + tx(B(" run is being prepared.", " đang được chuẩn bị."));
        return `
            <div class="lrn-hhero" data-coach="dash-hero">
                <div class="lrn-heyebrow">${esc(tx(B("July 2026 payroll", "Kỳ lương tháng 7/2026")))}</div>
                <div class="lrn-hh1">${esc(tx(B("July payroll is at step 2 of 5", "Kỳ lương tháng 7 đang ở bước 2 trên 5")))}</div>
                <p class="lrn-note">${esc(sentence)}</p>
                <div class="lrn-strip" data-coach="dash-needs"><b>${ic("alert-triangle")}${esc(tx(B("Needs you", "Cần bạn")))}</b>
                    <span class="lrn-chip warn">${esc(tx(B("Settlement to check", "Quyết toán cần kiểm tra")))}</span>
                    <span class="lrn-chip warn">${esc(tx(B("Contract renewal to start", "Gia hạn hợp đồng cần bắt đầu")))}</span></div>
                <ol class="lrn-hjourney">${steps}</ol>
                <button class="lrn-btn pri" data-coach="dash-runpayroll">${ic("play")}${
                    esc(tx(B("Continue preparing F&B", "Tiếp tục chuẩn bị F&B")))}</button>
                <button class="lrn-btn ghost">${ic("layers")}${esc(tx(B("Open pay runs", "Mở các đợt lương")))}</button>
            </div>
            <div class="lrn-period" data-coach="dash-period">
                <div class="lrn-periodline">${ic("bar-chart")}<b>${esc(tx(B("Payroll, month by month", "Lương, theo từng tháng")))}</b>
                    <span class="lrn-chip">${esc(tx(B("Net pay", "Lương thực nhận")))}</span></div>
                <div class="lrn-hcols">${cols}</div>
                <p class="lrn-note">${esc(tx(B(
                    "Click a month to read its figures below. ← → walk the months · Esc back to the latest.",
                    "Bấm vào một tháng để đọc số liệu bên dưới. ← → đi qua các tháng · Esc về tháng gần nhất.")))}</p>
            </div>
            <div class="lrn-grid g4" data-coach="dash-kpis">
                ${fig(B("People paid", "Số người được trả lương"), N(f.people))}
                ${fig(B("Net pay", "Lương thực nhận"), cm(f.net))}
                ${fig(B("Average net per person", "Thực nhận bình quân mỗi người"), cm(f.avg))}
                ${fig(B("Total cost to the company", "Tổng chi phí của công ty"), "—")}
            </div>
            <div class="lrn-grid g3 top">
                <div class="lrn-panel" data-coach="dash-formula">
                    <h3>${ic("calculator")}${esc(tx(B("Pay schemes", "Chương trình lương")))}</h3>
                    <p class="lrn-note">${esc(N(p.schemes.active) + SP + tx(B("schemes in use", "chương trình lương đang dùng"))
                        + " · " + N(p.schemes.components) + SP + tx(B("components", "thành phần")))}</p>
                    <button class="lrn-link">${esc(tx(B("Open Formula Studio →", "Mở Xưởng công thức →")))}</button>
                </div>
            </div>`;
    },

    /* ------------------------------------------------------ Home › Approvals
       THE ONE INBOX (pb_approval_config inbox.xml), as it looks inside Home.
       The ai-* anchors are the ones step 2 added to the product template, so
       a lesson here and the helper on the live screen point at the same
       controls. The drawer is drawn OPEN on the July run: in the product it
       opens when you press a card. */
    approvals() {
        const inbox = PRACTICE.inbox;
        const req = inbox.requests;
        const mine = req[0];
        const other = req[1];
        const tabs = [
            [B("My approvals", "Phê duyệt của tôi"), inbox.tabs.mine],
            [B("All I can see", "Tất cả tôi xem được"), inbox.tabs.all],
            [B("Sent back", "Đã trả lại"), inbox.tabs.back],
            [B("Finished", "Đã xong"), inbox.tabs.done],
        ].map(([label, n], i) => `<button aria-selected="${i === 0}">${esc(tx(label))}<span class="lrn-tabn">${N(n)}</span></button>`).join("");
        const card = (r, anchored) => {
            const steps = r.mine ? ROUTE.steps : r.route;
            const who = r.mine ? ROUTE.steps[r.at].who : r.waiting;
            const badge = r.mine
                ? `<span class="lrn-chip a">${esc(tx(B("Your turn", "Đến lượt bạn")))}</span>` : "";
            const sub = tx(r.process) + DOT + r.scope + DOT + tx(B("sent in by", "gửi bởi")) + SP + r.sentBy
                + "," + SP + tx(r.when);
            const amount = r.amount ? `<div class="lrn-reqamt">${esc(M(r.amount))}</div>
                <div class="lrn-sub2">${esc(N(r.count) + SP + tx(B("payslips", "phiếu lương")))}</div>` : "";
            const cardAnchor = anchored ? 'data-coach="ai-card"' : "";
            const routeAnchor = anchored ? 'data-coach="ai-route"' : "";
            return `<div class="lrn-req ${r.mine ? "mine" : ""}" ${cardAnchor}>
                <div class="lrn-reqmain">
                    <div class="lrn-reqt"><b>${esc(tx(r.title))}</b>${badge}</div>
                    <div class="lrn-sub2">${esc(sub)}</div>
                    <div class="lrn-reqfacts"><span class="lrn-chip warn">${esc(tx(B("Waiting for a decision", "Đang chờ quyết định")))}</span>
                        <span class="lrn-chip">${esc(ROUTE.name)}${SP}· v1</span>
                        <span class="lrn-sub2">${esc(tx(B("Waiting for", "Đang chờ")))}${SP}${esc(who)}</span></div>
                    <div class="lrn-rt" ${routeAnchor}>${routeDots(steps, r.at)}</div>
                </div>
                <div class="lrn-reqright">${amount}
                    <div class="lrn-sub2">${esc(tx(r.kind))}</div>
                    <div class="lrn-reqdue">${esc(tx(r.due))}</div>
                </div>
            </div>`;
        };
        const facts = inbox.facts.map((x) => `<div class="lrn-cr"><span>${esc(tx(x.k))}</span>
                <b>${esc(x.money ? M(x.v) : tx(x.v))}</b></div>`).join("");
        const timeline = ROUTE.steps.map((s, i) => {
            const state = i < mine.at ? B("approved", "đã phê duyệt")
                : i === mine.at ? B("waiting — your turn", "đang chờ — đến lượt bạn") : B("next", "tiếp theo");
            return `<div class="lrn-atl ${i < mine.at ? "done" : i === mine.at ? "cur" : ""}">
                <span class="lrn-atldot"></span><b>${esc(tx(s.title))}</b>
                <span class="lrn-sub2">${esc(s.who)}${SP}·${SP}${esc(tx(state))}</span></div>`;
        }).join("");
        const moneyLine = N(inbox.tabs.mine) + SP + tx(B("waiting for you", "đang chờ bạn")) + DOT + M(mine.amount);
        return `
            <div class="lrn-strip" data-coach="ai-head">
                <button class="lrn-btn">${ic("send")}${esc(tx(B("Ask for a sign-off", "Xin một chữ ký duyệt")))}</button>
                <button class="lrn-btn ghost">${ic("git-branch")}${esc(tx(B("Workflows", "Luồng phê duyệt")))}</button>
                <button class="lrn-btn ghost">${ic("rotate-ccw")}${esc(tx(B("Refresh", "Làm mới")))}</button>
            </div>
            <div class="lrn-seg" data-coach="ai-scope">
                <button aria-pressed="true">${esc(tx(B("Mine", "Của tôi")))}</button>
                <button aria-pressed="false">${esc(tx(B("My team", "Nhóm của tôi")))}</button>
                <button aria-pressed="false">${esc(tx(B("Everyone", "Tất cả mọi người")))}</button>
            </div>
            <div class="lrn-tabs" data-coach="ai-tabs">${tabs}</div>
            <!-- FILTER wave 4 (2026-10-31): the four tabs are the first views
                 of the shared filter panel; after them come My turn today,
                 Late, Sent back to me, Finished this month and Pay area
                 waiting, then the Filters button and the search. -->
            <div class="lrn-strip" data-coach="pbam-filters">
                <span class="lrn-chip">${esc(tx(B("Late", "Trễ hạn")))}</span>
                <span class="lrn-chip">${esc(tx(B("Pay area waiting", "Mảng lương đang chờ")))}</span>
                <span class="lrn-chip">${ic("sliders")}${esc(tx(B("Filters", "Bộ lọc")))}</span>
                <span class="lrn-chip">${ic("search")}${esc(tx(B("Search what it is, who sent it in or the kind of request", "Tìm theo nội dung, người gửi hoặc loại yêu cầu")))}</span>
            </div>
            <p class="lrn-note lrn-moneyline"><b>${esc(moneyLine)}</b>${SP}${esc(tx(B(
                "Amounts are never added across currencies.",
                "Số tiền không bao giờ được cộng chung giữa các loại tiền.")))}</p>
            <div class="lrn-grid g2 top">
                <div>
                    ${card(mine, true)}
                    <p class="lrn-note">${esc(tx(B(
                        "Also on All I can see — somebody else's turn:",
                        "Cũng có trong Tất cả tôi xem được — đến lượt người khác:")))}</p>
                    ${card(other, false)}
                </div>
                <div class="lrn-panel lrn-adrawer" data-coach="ai-drawer">
                    <h3>${ic("clipboard-check")}${esc(tx(mine.title))}</h3>
                    <p class="lrn-note">${esc(tx(mine.process) + DOT + ROUTE.name)}</p>
                    <h4>${esc(tx(B("The facts, as they were when it was sent in",
                                  "Các dữ kiện, đúng như lúc được gửi")))}</h4>
                    <div class="lrn-calc" data-coach="ai-facts">${facts}</div>
                    <h4>${esc(tx(B("The route", "Lộ trình")))}</h4>
                    <div class="lrn-atlwrap">${timeline}</div>
                    <div class="lrn-decide" data-coach="ai-decide">
                        <button class="lrn-btn ghost danger" data-coach="ai-turndown">${ic("x")}${esc(tx(B("Turn it down", "Từ chối")))}</button>
                        <button class="lrn-btn ghost" data-coach="ai-sendback">${ic("undo")}${esc(tx(B("Send it back", "Trả lại")))}</button>
                        <button class="lrn-btn pri" data-coach="ai-approve">${ic("check")}${esc(tx(B("Approve", "Phê duyệt")))}</button>
                    </div>
                    <div class="lrn-decide2">
                        <button class="lrn-btn sm ghost" data-coach="ai-move">${ic("users")}${esc(tx(B("Move it to somebody else", "Chuyển cho người khác")))}</button>
                        <button class="lrn-btn sm ghost" data-coach="ai-withdraw">${ic("rotate-ccw")}${esc(tx(B("Withdraw it", "Thu hồi")))}</button>
                    </div>
                    <p class="lrn-note">${esc(tx(B(
                        "Move it to somebody else shows only for whoever looks after this workflow, and Withdraw it only for the person who sent it in. They are drawn here so you know they exist.",
                        "Nút Chuyển cho người khác chỉ hiện với người phụ trách luồng phê duyệt này, còn nút Thu hồi chỉ hiện với người đã gửi. Chúng được vẽ ở đây để bạn biết chúng tồn tại.")))}</p>
                    <p class="lrn-note">${esc(tx(B(
                        "Approving records your name, the time, and exactly the facts above as they were when this was sent in.",
                        "Phê duyệt sẽ ghi lại tên bạn, thời điểm, và đúng các dữ kiện ở trên như lúc yêu cầu được gửi.")))}</p>
                </div>
            </div>`;
    },

    /* --------------------------------------------------------- Employees */
    /* LEARN REFRESH step 5 — People › Employees as people.xml draws it in the
       hub: Contracts / Select / Add employee, the quiet numbers line, the
       status chips, the roster with each row's own "Contract" button — and
       that button's drawer (pb_contracts contract_360), drawn open on Mai. */
    employees() {
        const p = PRACTICE.people;
        const k = p.kpis;
        const dr = p.drawer;
        const nums = [[B("Headcount", "Số lượng nhân sự"), N(k.headcount)],
                      [B("Running contracts", "Hợp đồng đang hiệu lực"), N(k.running)],
                      [B("Expiring within 30 days", "Hết hạn trong 30 ngày"), N(k.expiring)],
                      [B("New this month", "Mới trong tháng này"), N(k.newHires)],
                      [B("Not payroll-ready", "Chưa sẵn sàng tính lương"), N(p.rows.filter((r) => !r.ready).length)],
                      [B("Monthly wage", "Lương hàng tháng"), M(k.wageBill)],
                      [B("Payroll-ready", "Sẵn sàng trả lương"), N(k.readyPct) + "%"]]
            .map(([l, v]) => `<span><b>${esc(v)}</b>${SP}${esc(tx(l))}</span>`).join("");
        let rowDoor = false;
        const rows = p.rows.map((r) => {
            const meta = tx(r.job) + DOT + tx(r.emp.dept);
            const expiry = r.expiresIn
                ? `<span class="lrn-chip warn">${ic("alert-triangle")}${N(r.expiresIn)}d</span>` : "";
            const tip = r.ready ? tx(EN("Payroll ready")) : tx(r.blocker || EN("No running contract"));
            const door = rowDoor ? "" : ATTR_PE_ROWCONTRACT;
            rowDoor = true;
            return `
            <div class="lrn-row ${r.ready ? "" : "hit"}">
                <span class="lrn-avatar">${esc(initial(r.emp.name))}</span>
                <span><span class="lrn-nm">${esc(r.emp.name)}</span><br>
                    <span class="lrn-sub2">${esc(meta)}</span></span>
                <span class="lrn-rr"><span class="lrn-chip">${esc(tx(EN("Running")))}</span>${expiry}
                    <b class="lrn-money">${esc(M(r.emp.base))}</b>
                    <span class="lrn-chip ${r.ready ? "ok" : "danger"}" title="${esc(tip)}">${ic(r.ready ? "check-circle" : "alert-triangle")}</span>
                    <button class="lrn-btn sm ghost" ${door}>${ic("file-text")}${esc(tx(B("Contract", "Hợp đồng")))}</button></span>
            </div>`;
        }).join("");
        const terms = dr.terms.map(([g, fields]) => `<span class="lrn-clabel">${esc(tx(g))}</span>${
            fields.map(([l, v]) => `<div class="lrn-kv2"><span>${esc(tx(l))}</span><b>${
                esc(typeof v === "number" ? M(v) : tx(v))}</b></div>`).join("")}`).join("");
        const comps = dr.comps.map((c) => `<div class="lrn-kv2"><span><b>${esc(c.code)}</b>${SP}${esc(tx(c.name))}<br>
            <span class="lrn-chip ${c.tone}">${esc(tx(c.src))}</span>${c.fill
                ? `${SP}<span class="lrn-chip warn">${ic("sparkles")}${esc(tx(c.fill))}</span>` : ""}</span><b>${
                esc(c.word ? tx(c.word) : M(c.v))}</b></div>`).join("");
        const hist = dr.history.map((h) => `<div class="lrn-kv2"><span>${esc(tx(h.what))}<br><span class="lrn-sub2">${
            esc(h.when)}${DOT}${esc(tx(h.src))}</span></span><b>${esc(M(h.from))}${ARROW}${esc(M(h.to))}</b></div>`).join("");

        return `
            <div class="lrn-zhead" data-coach="pe-head"><span class="lrn-push"></span>
                <button class="lrn-btn sm" data-coach="pe-contracts" ${ATTR_CONTRACTS}>${ic("file-text")}${esc(tx(B("Contracts", "Hợp đồng")))}</button>
                <button class="lrn-btn sm ghost" data-coach="pe-bulk">${ic("list-checks")}${esc(tx(EN("Select")))}</button>
                <button class="lrn-btn sm pri" data-coach="rep-newemp-open">${ic("plus")}${esc(tx(B("Add employee", "Thêm nhân viên")))}</button>
            </div>
            <div class="lrn-ynums" data-coach="pe-kpis">${nums}</div>
            <!-- FILTER program (2026-10-30): the shared filter panel. View tabs,
                 a Filters button that opens the left panel, the search, and the
                 applied filters as chips. The numbers above still filter. -->
            <div class="lrn-strip" data-coach="pe-filters">
                <span class="lrn-chip b">${esc(tx(B("All employees", "Tất cả nhân viên")))}</span>
                <span class="lrn-chip">${esc(tx(B("Not payroll-ready", "Chưa sẵn sàng tính lương")))}</span>
                <span class="lrn-chip">${ic("sliders")}${esc(tx(B("Filters", "Bộ lọc")))}</span>
                <span class="lrn-chip">${ic("search")}${esc(tx(B("Search name, job, department, email…", "Tìm tên, công việc, phòng ban, email…")))}</span>
            </div>
            <div class="lrn-ywf">
                <div class="lrn-ywfmain">
                    <div class="lrn-rows" data-coach="pe-roster">${rows}</div>
                    <p class="lrn-note">${esc(tx(B(
                        "Headcount counts everybody the practice company employs; the four rows are a sample. The wage is the contract's monthly wage.",
                        "Số lượng nhân sự đếm mọi người công ty thực hành đang thuê; bốn dòng là một mẫu. Mức lương là lương tháng trên hợp đồng.")))}</p>
                </div>
                <aside class="lrn-panel lrn-ydock">
                    <h3>${esc(dr.name)}</h3>
                    <span class="lrn-sub2">${esc(dr.ref)}</span>
                    <div class="lrn-strip"><span class="lrn-chip">${esc(tx(dr.ends))}</span><span class="lrn-chip ok">${esc(tx(dr.state))}</span></div>
                    <div class="lrn-tabs" data-coach="cd-tabs">${[B("Terms", "Điều khoản"), B("Components", "Thành phần"), B("History", "Lịch sử")].map(
                        (t, i) => `<button aria-selected="${i === 0}">${esc(tx(t))}</button>`).join("")}</div>
                    <div data-coach="cd-body">
                        <div class="lrn-panel" data-coach="rep-cd-terms">${terms}</div>
                        <div class="lrn-panel" data-coach="rep-cd-comps">
                            <span class="lrn-sub2">${esc(tx(B("Paid by", "Trả lương theo")))}${SP}<b>${esc(dr.scheme)}</b></span>${comps}</div>
                        <div class="lrn-panel" data-coach="rep-cd-history">${hist}</div>
                    </div>
                    <div class="lrn-strip lrn-cdsave" data-coach="cd-save">
                        <button class="lrn-btn sm ghost">${esc(tx(B("Discard", "Bỏ thay đổi")))}</button>
                        <button class="lrn-btn sm pri">${ic("check")}${esc(tx(B("Save 1 change", "Lưu 1 thay đổi")))}</button>
                    </div>
                </aside>
            </div>
            ${newEmployeeHTML()}`;
    },

    /* --------------------------------------------------------- Org chart */
    /* ORG CHART (2026-11-05) — People › Org chart as pb_orgchart's
       orgchart.xml draws it, in its List view: Find me / Export / Plans /
       Plan changes, the six numbers, the search and the view switch, one row
       per person indented under their manager ("+N" on a folded team), the
       no-manager lane, the bar two picked people open, the time machine
       button, and the side panel open on Mai. The tree drawing itself is not
       copied — the List view is the same chart, and every lesson step that
       stands on a real control plays on the real tab when it can. */
    orgchart() {
        const o = PRACTICE.orgchart;
        const nums = `<span><b>${esc(tx(o.avgSpan))}</b>${SP}${esc(tx(B("per manager", "mỗi quản lý")))}</span>${
            o.numbers.map(([l, v]) => `<span><b>${esc(N(v))}</b>${SP}${esc(tx(l))}</span>`).join("")}`;
        const views = [B("Top-down", "Từ trên xuống"), B("Sideways", "Ngang"), B("Teams", "Các nhóm"), B("List", "Danh sách")]
            .map((v, i) => `<span class="lrn-chip ${i === 3 ? "b" : ""}">${esc(tx(v))}</span>`).join("");
        const rows = o.rows.map((r) => {
            const who = r.role ? tx(B("Open role", "Vị trí đang tuyển")) : r.name;
            const meta = tx(r.title) + DOT + tx(r.team);
            const fold = r.folded
                ? `<span class="lrn-chip" title="${esc(tx(B("Expand team (Space)", "Mở rộng nhóm (Space)")))}">${ic("plus")}${esc(N(r.total))}</span>`
                : "";
            const tags = (r.picked ? `<span class="lrn-chip b">${ic("check")}</span>` : "")
                + (r.role ? `<span class="lrn-chip warn">${ic("briefcase")}</span>` : "");
            return `
            <div class="lrn-row ${r.open ? "hit" : ""}" style="padding-left:${12 + r.depth * 22}px">
                <span class="lrn-avatar">${r.role ? ic("briefcase") : esc(initial(r.name))}</span>
                <span><span class="lrn-nm">${esc(who)}</span><br>
                    <span class="lrn-sub2">${esc(meta)}</span></span>
                <span class="lrn-rr">${tags}${fold}${r.direct ? `<span class="lrn-sub2">${esc(tx(B("Direct", "Trực tiếp")))}${SP}<b>${esc(N(r.direct))}</b></span>` : ""}</span>
            </div>`;
        }).join("");
        const lone = `
            <div class="lrn-row">
                <span class="lrn-avatar">${esc(initial(o.lone.name))}</span>
                <span><span class="lrn-nm">${esc(o.lone.name)}</span><br>
                    <span class="lrn-sub2">${esc(tx(o.lone.title) + DOT + tx(o.lone.team))}</span></span>
                <span class="lrn-rr"><span class="lrn-chip danger">${esc(tx(B("No manager", "Chưa có quản lý")))}</span></span>
            </div>`;
        const mai = PRACTICE.people.rows[0];
        const chain = o.side.chain.map((n) => `<span class="lrn-chip">${esc(n)}</span>`).join(ic("chevron-right"));
        const hist = o.side.history.map((h) => `<div class="lrn-kv2"><span>${esc(tx(h.what))}<br><span class="lrn-sub2">${
            esc(h.when)}</span></span></div>`).join("");

        return `
            <div class="lrn-zhead"><span class="lrn-push"></span>
                <button class="lrn-btn sm ghost" data-coach="oc-findme">${ic("crosshair")}${esc(tx(B("Find me", "Tìm tôi")))}</button>
                <button class="lrn-btn sm ghost" data-coach="oc-export">${ic("download")}${esc(tx(B("Export", "Xuất")))}</button>
                <button class="lrn-btn sm ghost" data-coach="oc-plans">${ic("list-checks")}${esc(tx(B("Plans", "Kế hoạch")))}</button>
                <button class="lrn-btn sm pri" data-coach="oc-plan">${esc(tx(B("Plan changes", "Lập kế hoạch")))}</button>
            </div>
            <div class="lrn-ynums" data-coach="oc-kpis">${nums}</div>
            <div class="lrn-strip">
                <span class="lrn-chip" data-coach="oc-search">${ic("search")}${esc(tx(B("Find a person, title or team…", "Tìm người, chức danh hoặc nhóm…")))}</span>
                <span class="lrn-push"></span>
                <span class="lrn-strip" data-coach="oc-views">${views}</span>
            </div>
            <div class="lrn-ywf">
                <div class="lrn-ywfmain">
                    <div class="lrn-rows" data-coach="oc-canvas">${rows}
                        <p class="lrn-sub2">${ic("users")}${esc(tx(B("No manager yet · drag onto a manager, or pick several",
                            "Chưa có quản lý · kéo vào một quản lý, hoặc chọn nhiều người")))}</p>${lone}
                    </div>
                    <div class="lrn-strip" data-coach="oc-pickbar">
                        <span class="lrn-chip b">${ic("users")}${esc(tx(B("2 people selected", "Đã chọn 2 người")))}</span>
                        <button class="lrn-btn sm pri">${esc(tx(B("Set manager…", "Đặt quản lý…")))}</button>
                        <button class="lrn-btn sm ghost">${esc(tx(B("Clear", "Xoá")))}</button>
                        <span class="lrn-sub2">${esc(tx(B("Drag any picked card onto a manager to move them all",
                            "Kéo bất kỳ thẻ đã chọn nào vào một quản lý để chuyển tất cả")))}</span>
                    </div>
                    <div class="lrn-strip">
                        <button class="lrn-btn sm ghost" data-coach="oc-time">${ic("clock")}${esc(tx(B("Today", "Hôm nay")))}</button>
                    </div>
                    <p class="lrn-note">${esc(tx(B(
                        "The practice company in the List view. The real tab also draws the chart top-down or sideways, with a card per person.",
                        "Công ty thực hành ở dạng Danh sách. Tab thật còn vẽ sơ đồ từ trên xuống hoặc ngang, mỗi người một thẻ.")))}</p>
                </div>
                <aside class="lrn-panel lrn-ydock" data-coach="oc-side">
                    <h3>${esc(mai.emp.name)}</h3>
                    <span class="lrn-sub2">${esc(tx(mai.job) + DOT + tx(mai.emp.dept))}</span>
                    <div class="lrn-strip">${chain}${ic("chevron-right")}<b>${esc(mai.emp.name)}</b></div>
                    <div class="lrn-kv2"><span>${esc(tx(B("Reports to", "Báo cáo cho")))}</span><b>${esc(EMP.trang.name)}</b></div>
                    <div class="lrn-tabs">${[B("Team (1)", "Nhóm (1)"), B("Peers", "Đồng cấp"), B("History", "Lịch sử")].map(
                        (t, i) => `<button aria-selected="${i === 2}">${esc(tx(t))}</button>`).join("")}</div>
                    <div class="lrn-panel">${hist}</div>
                </aside>
            </div>`;
    },

    /* --------------------------------------------------------- Contracts */
    contracts() {
        const c = PRACTICE.contracts;
        const k = c.kpis;
        const rows = c.rows.map((r) => {
            const meta = tx(r.kind) + DOT + tx(r.period);
            const expiry = r.expiresIn
                ? `<span class="lrn-chip warn">${ic("alert-triangle")}${N(r.expiresIn)}${
                    SP}${esc(tx(B("days", "ngày")))}</span>`
                : "";
            return `
            <div class="lrn-row">
                <span class="lrn-avatar">${esc(initial(r.emp.name))}</span>
                <span><span class="lrn-nm">${esc(r.emp.name)}
                        <span class="lrn-faint">${esc(r.emp.code)}</span></span><br>
                    <span class="lrn-sub2">${esc(meta)}</span></span>
                <span class="lrn-rr">${expiry}
                    <span class="lrn-chip">${esc(tx(r.badge))}</span>
                    <b class="lrn-money">${esc(M(r.emp.base))}</b></span>
            </div>`;
        }).join("");

        return `
            <div class="lrn-strip" data-coach="ct-head">
                <button class="lrn-btn pri">${ic("plus")}${
                    esc(tx(B("New contract", "Hợp đồng mới")))}</button>
            </div>
            <div class="lrn-ynums" data-coach="ct-kpis">${[
                    [B("Running", "Đang hiệu lực"), N(k.running)],
                    [B("Expiring within 30 days", "Hết hạn trong 30 ngày"), N(k.expiring)],
                    [B("Draft", "Nháp"), N(k.draft)],
                    [B("Expired", "Đã hết hạn"), N(k.expired)],
                    [B("Monthly wage", "Lương hàng tháng"), M(k.wageBill)],
                    [B("Average wage", "Lương trung bình"), M(k.avgWage)]].map(
                    ([l, v]) => `<span><b>${esc(v)}</b>${SP}${esc(tx(l))}</span>`).join("")}</div>
            <!-- LEARN REFRESH 2: "Where every contract is" — each figure above
                 presses a step; Running covers Running and Ending soon. The
                 old status buttons are gone (446560e70). -->
            <div class="lrn-steps">${stepButtons([
                { label: B("Draft", "Nháp"), count: k.draft }, { label: B("Running", "Đang hiệu lực"), count: k.running, on: true },
                { label: B("Ending soon", "Sắp kết thúc"), count: k.expiring }, { label: B("Ended", "Đã kết thúc"), count: k.expired }], B("", ""))}</div>
            <!-- FILTER W1 (2026-10-31): the shared filter panel, as on
                 Employees. View tabs, a Filters button that opens the left
                 panel, the search. The steps and numbers above still filter. -->
            <div class="lrn-strip" data-coach="ct-filters">
                <span class="lrn-chip b">${esc(tx(B("All contracts", "Tất cả hợp đồng")))}</span>
                <span class="lrn-chip">${esc(tx(B("Ending within 30 days", "Kết thúc trong 30 ngày")))}</span>
                <span class="lrn-chip">${ic("sliders")}${esc(tx(B("Filters", "Bộ lọc")))}</span>
                <span class="lrn-chip">${ic("search")}${esc(tx(B("Search person, reference, structure, job…", "Tìm người, mã hợp đồng, cơ cấu lương, công việc…")))}</span>
            </div>
            <div class="lrn-panel">
                <h3>${ic("file-text")}${esc(tx(B("Contracts", "Hợp đồng")))}</h3>
                <div class="lrn-rows" data-coach="ct-roster">${rows}</div>
                <p class="lrn-note">${esc(tx(B(
                    "A draft contract is not paid. It is the same person as on Employees, read as the agreement payroll is computed from.",
                    "Hợp đồng ở trạng thái Nháp thì không được trả lương. Vẫn là con người ấy như bên Nhân viên, nhưng đọc dưới dạng thoả thuận mà hệ thống lương dựa vào để tính.")))}</p>
            </div>`;
    },

    /* ---------------------------------------------------------- Insights
       LEARN REFRESH step 5: Insights › Pulse as insights.xml draws it inside
       the hub — the hero (the LATEST run in any state, month against month),
       three figures that open Explorer, Cost story with its window chips,
       the leaderboard and the statutory split, the workforce pulse. */
    insights() {
        const d = PRACTICE.insights;
        const months = d.months.map((m) => `
            <div class="lrn-cr"><span>${esc(tx(m.period))}</span>
                <b>${esc(M(m.net))}</b></div>`).join("");
        const depts = d.departments.map((x) => {
            const heads = N(x.heads) + SP + T("employees");
            return `
            <div class="lrn-row">
                <span><span class="lrn-nm">${esc(tx(x.label))}</span><br>
                    <span class="lrn-sub2">${esc(heads)}</span></span>
                <span class="lrn-rr"><b class="lrn-money">${esc(M(x.v))}</b></span>
            </div>`;
        }).join("");
        const stat = d.statutory.map((x) => `
            <div class="lrn-cr"><span>${esc(tx(x.label))}</span>
                <b>${esc(M(x.v))}</b></div>`).join("");
        const pulse = d.pulse.map((x) => `
            <span class="lrn-statpill"><b>${N(x.v)}</b>${esc(tx(x.label))}</span>`).join("");
        const heroSub = tx(d.headlineScope) + DOT + P(d.deltaPct) + SP
            + tx(B("vs June 2026", "so với Tháng 6/2026"));
        const figs = [[B("active headcount", "nhân sự đang làm việc"), N(PRACTICE.people.kpis.headcount)],
                      [B("avg cost / employee", "chi phí bình quân / nhân viên"), M(d.costPerEmployee)],
                      [B("employer contributions", "đóng góp của doanh nghiệp"), M(PRACTICE.statutory.employerLeg)]]
            .map(([l, v]) => `<button class="lrn-kpi"><div class="lrn-kv">${esc(v)}</div><div class="lrn-kt"><span>${esc(tx(l))}</span></div></button>`).join("");
        const windows = ["3M", "6M", "12M"].map((w, i) => `<button class="lrn-chip ${i === 0 ? "b" : ""}">${w}</button>`).join("");

        return `
            <div class="lrn-herocta" data-coach="in-hero">
                ${ic("trending-up")}
                <span><b>${esc(M(d.headline))}</b>${SP}<span class="lrn-sub2">${esc(tx(B("net payroll", "lương thực chi")))}</span><br>
                    <span class="lrn-sub2">${esc(heroSub)}</span></span>
                ${statusChip("payrun", d.headlineState)}
            </div>
            <div class="lrn-grid g3">${figs}</div>
            <div class="lrn-panel" data-coach="in-trend">
                <h3>${ic("bar-chart")}${esc(tx(B("Cost story", "Diễn biến chi phí")))}<span class="lrn-push"></span>${windows}</h3>
                <div class="lrn-calc">${months}</div>
            </div>
            <div class="lrn-grid g2 top" data-coach="in-duo">
                <div class="lrn-panel">
                    <h3>${ic("layers")}${esc(tx(B("Department leaderboard", "Xếp hạng phòng ban")))}</h3>
                    <div class="lrn-strip"><button class="lrn-chip b">${esc(tx(B("Total", "Tổng")))}</button>
                        <button class="lrn-chip">${esc(tx(B("Per head", "Bình quân đầu người")))}</button></div>
                    <div class="lrn-rows">${depts}</div>
                </div>
                <div class="lrn-panel">
                    <h3>${ic("shield-check")}${esc(tx(B("Statutory split", "Cơ cấu khoản đóng bắt buộc")))}</h3>
                    <div class="lrn-calc">${stat}</div>
                </div>
            </div>
            <div class="lrn-panel">
                <h3>${ic("heart")}${esc(tx(B("Workforce pulse", "Nhịp nhân sự")))}</h3>
                <div class="lrn-statpills" data-coach="in-pulse">${pulse}</div>
            </div>
            <div class="lrn-herocta" data-coach="in-explore">
                ${ic("sparkles")}
                <span><b>${esc(tx(B("Ask something else", "Hỏi cái gì khác")))}</b></span>
            </div>`;
    },

    /* ---------------------------------------------------------- Explorer
       LEARN REFRESH step 5: explorer.xml's own order — Starting points
       (Compare schemes among them), the rail (Measure / By / Over), When,
       Where (with the default "Main runs only" tag), then the headline with
       Per person and Explain. */
    explorer() {
        const x = PRACTICE.explorer;
        const rows = x.rows.map((r) => `
            <div class="lrn-cr"><span>${esc(tx(r.label))}</span>
                <b>${esc(M(r.v))}</b></div>`).join("");
        const headline = tx(x.measure) + SP + tx(B("by", "theo")) + SP + tx(x.dimension);
        const starts = [EN("Cost Explorer"), B("Compare schemes", "So sánh các phương án lương"), EN("Across the group")]
            .map((c) => `<span class="lrn-chip">${ic("compass")}${esc(tx(c))}</span>`).join("");
        const when = [B("This month", "Tháng này"), B("Last month", "Tháng trước"), B("This year", "Năm nay")]
            .map((w, i) => `<button class="lrn-chip ${i === 1 ? "b" : ""}">${esc(tx(w))}</button>`).join("");
        return `
            <div class="lrn-strip" data-coach="ex-head">
                <span class="lrn-sub2">${esc(tx(B("Starting points", "Điểm xuất phát")))}</span>${starts}
            </div>
            <div class="lrn-panel" data-coach="ex-rail">
                <div class="lrn-kv2"><span>${esc(tx(B("Measure", "Chỉ tiêu")))}</span><b>${esc(tx(x.measure))}</b></div>
                <div class="lrn-kv2"><span>${esc(tx(B("By", "Theo")))}</span><b>${esc(tx(x.dimension))}</b></div>
                <div class="lrn-kv2"><span>${esc(tx(B("Over", "Chia theo thời gian")))}</span><b>${esc(tx(B("No split", "Không chia")))}</b></div>
            </div>
            <div class="lrn-strip" data-coach="ex-when"><span class="lrn-sub2">${esc(tx(B("When", "Khi nào")))}</span>${when}</div>
            <div class="lrn-strip" data-coach="ex-filters">
                <span class="lrn-sub2">${esc(tx(B("Where", "Ở đâu")))}</span>
                <span class="lrn-chip b">${esc(tx(B("Main runs only", "Chỉ các kỳ lương chính")))}${ic("x")}</span>
                <button class="lrn-chip">${ic("plus")}${esc(tx(B("Add filter", "Thêm bộ lọc")))}</button>
            </div>
            <div class="lrn-panel">
                <div class="lrn-kv2" data-coach="ex-headline">
                    <span>${esc(headline)}</span><b class="lrn-money">${esc(M(x.total))}</b>
                </div>
                <div class="lrn-strip"><button class="lrn-btn sm ghost">${esc(tx(B("Per person", "Trên mỗi người")))}</button>
                    <button class="lrn-btn sm ghost">${ic("sparkles")}${esc(tx(B("Explain", "Giải thích")))}</button></div>
                <div class="lrn-calc" data-coach="ex-table">${rows}</div>
            </div>
            ${compareHTML()}`;
    },

    /* ------------------------------------------------ Insights › Workforce */
    workforcean() {
        const w = PRACTICE.workforce;
        const k = w.kpis;
        const chart = w.months.map((m) => `
            <div class="lrn-cr"><span>${esc(tx(m.period))}</span>
                <b>${N(m.employees)}</b></div>`).join("");
        const exceptions = w.exceptions.map((e) => `
            <div class="lrn-cr"><span>${esc(tx(e.label))}</span><b>${N(e.v)}</b></div>`).join("");
        const ot = w.overtime.map((o) => `
            <div class="lrn-row">
                <span class="lrn-avatar">${esc(initial(o.emp.name))}</span>
                <span><span class="lrn-nm">${esc(o.emp.name)}</span></span>
                <span class="lrn-rr"><b class="lrn-money">${esc(M(o.v))}</b></span>
            </div>`).join("");
        const nums = [[B("employees paid", "nhân viên được trả lương"), N(k.paid)], [B("joined", "đã vào làm"), N(k.joiners)],
                      [B("left", "đã nghỉ"), N(k.leavers)], [B("cost per head", "chi phí bình quân đầu người"), M(k.perHead)]]
            .map(([l, v]) => `<span><b>${esc(v)}</b>${SP}${esc(tx(l))}</span>`).join("");
        return `
            <div class="lrn-strip" data-coach="wa-head">
                ${["1M", "3M", "6M", "12M"].map((x, i) => `<button class="lrn-chip ${i === 1 ? "b" : ""}">${x}</button>`).join("")}
            </div>
            <div class="lrn-tabs" data-coach="wa-filters">
                ${[B("All divisions", "Tất cả các bộ phận"), B("All departments", "Tất cả phòng ban")].map(
                    (f, i) => `<button aria-selected="${i === 0}">${esc(tx(f))}</button>`).join("")}
            </div>
            <div class="lrn-ynums" data-coach="wa-kpis">${nums}</div>
            <div class="lrn-panel" data-coach="wa-chart">
                <h3>${ic("bar-chart")}${esc(tx(B("Headcount paid", "Số người được trả lương")))}</h3>
                <div class="lrn-calc">${chart}</div>
            </div>
            <div class="lrn-grid g2 top" data-coach="wa-duo">
                <div class="lrn-panel">
                    <h3>${ic("alert-triangle")}${esc(tx(B("Attendance exceptions", "Bất thường chấm công")))}</h3>
                    <div class="lrn-calc">${exceptions}</div>
                </div>
                <div class="lrn-panel">
                    <h3>${ic("clock")}${esc(tx(B("Overtime load", "Khối lượng tăng ca")))}</h3>
                    <div class="lrn-rows">${ot}</div>
                </div>
            </div>`;
    },

    /* --------------------------- Insights › Payroll Report and Budget
       LEARN REFRESH step 5: one replica, two tabs. The report's words are
       English in the product (an inline template); Budget's are translated. */
    reports() {
        const r = PRACTICE.reports.report;
        const bg = PRACTICE.reports.budget;
        const kpis = [[B("Employees", "Nhân viên"), N(r.employees)], [B("Total Gross", "Tổng thu nhập"), M(r.gross)],
                      [B("Total Deductions", "Tổng khấu trừ"), M(r.deductions)], [B("Total Net Pay", "Tổng thực lĩnh"), M(r.net)], [B("Changes", "Thay đổi"), N(r.changes)]]
            .map(([l, v]) => `<div class="lrn-kpi"><div class="lrn-kv">${esc(v)}</div><div class="lrn-kt"><span>${esc(tx(l))}</span></div></div>`).join("");
        const tiles = bg.functions.map((f) => `<div class="lrn-panel lrn-pcard"><b>${esc(tx(f.name))}</b>
            <span class="lrn-sub2">${esc(M(f.spent))}${SP}/${SP}${esc(M(f.budget))}</span>
            <span class="lrn-chip ${f.tone}">${esc(tx(f.reading))}</span></div>`).join("");
        const months = [B("Whole year", "Cả năm")].concat(bg.months).map((m, i) =>
            `<button class="lrn-chip ${i === 0 ? "b" : ""}">${esc(tx(m))}</button>`).join("");
        /* The five big figures (pb_budget budget_board.xml `bdg-kpis`, kept
           big on 2026-09-30), in the year's words. Added up from the same three
           functions the tiles below show; the year is gone to the end of July. */
        const bgBudget = bg.functions.reduce((t, f) => t + f.budget, 0);
        const bgSpent = bg.functions.reduce((t, f) => t + f.spent, 0);
        const bgHot = bg.functions.filter((f) => f.tone === "warn" || f.tone === "bad").length;
        const pace = Math.round(7 / 12 * 100);
        const burn = Math.round(bgSpent / bgBudget * 100);
        // The product's own short form (budget_board.js `short`): a tile has
        // room for four characters, not eleven digits.
        const short = (v) => (v >= 1e9 ? (v / 1e9).toFixed(1) + "bn" : (v / 1e6).toFixed(1) + "m");
        const bigs = [
            ["landmark", short(bgBudget), B("budget for the year", "ngân sách cho cả năm")],
            ["banknote", short(bgSpent), B("spent so far", "đã chi đến nay")],
            ["check-circle", short(bgBudget - bgSpent), B("left", "còn lại")],
            ["pie", `${N(burn)}%${SP}vs${SP}${N(pace)}%`, B("money gone, year gone", "tiền đã đi, năm đã trôi")],
            ["alert-triangle", N(bgHot), B("functions running warm or worse", "bộ phận đang nóng lên hoặc tệ hơn")],
        ].map(([i, v, l]) => `<div class="lrn-kpi"><div class="lrn-kv">${ic(i)}${esc(v)}</div><div class="lrn-kt"><span>${esc(tx(l))}</span></div></div>`).join("");
        return `
            <div class="lrn-panel">
                <h3>${ic("bar-chart")}${esc(tx(B("Payroll Report", "Báo cáo lương")))}</h3>
                <div class="lrn-strip">
                    <span class="lrn-chip" data-coach="rp-pick">${esc(tx(RUN.name))}${SP}(${N(RUN.employees)}${SP}${esc(tx(B("slips", "phiếu lương")))})</span>
                    <span class="lrn-strip" data-coach="rp-tabs">${[B("Earnings", "Thu nhập"), B("Deductions", "Khấu trừ"), B("Dept Summary", "Tổng hợp theo phòng ban")].map(
                        (t, i) => `<button class="lrn-chip ${i === 0 ? "b" : ""}">${esc(tx(t))}</button>`).join("")}</span>
                </div>
                <div class="lrn-grid g5" data-coach="rp-kpis">${kpis}</div>
                <!-- FILTER wave 8 (2026-10-31): the tables sit on the shared
                     filter panel; the totals above follow its filters. -->
                <div class="lrn-strip" data-coach="rp-filters">
                    <span class="lrn-chip b">${esc(tx(B("Everyone in this run", "Mọi người trong đợt này")))}</span>
                    <span class="lrn-chip">${esc(tx(B("Pay changed", "Lương thay đổi")))}</span>
                    <span class="lrn-chip">${esc(tx(B("New joiners this run", "Người mới vào trong đợt này")))}</span>
                    <span class="lrn-chip">${ic("sliders")}${esc(tx(B("Filters", "Bộ lọc")))}</span>
                    <span class="lrn-chip">${ic("search")}${esc(tx(B("Search a name, a job or a department", "Tìm theo tên, chức danh hoặc phòng ban")))}</span>
                </div>
            </div>
            <div class="lrn-panel">
                <h3>${ic("landmark")}${esc(tx(B("Budget", "Ngân sách")))}${SP}${bg.year}</h3>
                <div class="lrn-grid g5" data-coach="bg-kpis">${bigs}</div>
                <div class="lrn-strip" data-coach="bg-months">${months}</div>
                <div class="lrn-grid g3" data-coach="bg-heat">${tiles}</div>
                <p class="lrn-note">${esc(tx(B("Press a month, shift-press another, or drag across them.",
                    "Bấm một tháng, giữ Shift và bấm tháng khác, hoặc kéo qua các tháng.")))}</p>
            </div>`;
    },

    /* -------------------------------------------------- Government Reports */
    govreports() {
        const g = PRACTICE.govreports;
        const chips = g.countries.map((c, i) =>
            `<button aria-selected="${i === g.selected}">${esc(tx(c))}</button>`).join("");
        const groups = g.groups.map((grp) => {
            const tiles = grp.reports.map((r) => `
                <div class="lrn-row">
                    <span class="lrn-avatar">${ic("file-text")}</span>
                    <span><span class="lrn-nm">${esc(r.en)}</span><br>
                        <span class="lrn-sub2">${esc(r.vi)}</span></span>
                    <span class="lrn-rr"><button class="lrn-btn sm pri">${
                        esc(tx(B("Generate", "Kết xuất")))}</button></span>
                </div>`).join("");
            return `
            <div class="lrn-panel">
                <h3>${ic(grp.icon)}${esc(tx(grp.label))}</h3>
                <div class="lrn-rows">${tiles}</div>
            </div>`;
        }).join("");
        const head = tx(g.country) + DOT + tx(g.period);

        // ONE STATE OR THE OTHER, never both. The product is a t-if/t-else on
        // `available`: a country whose payroll module is installed shows its
        // tiles, and one whose module is not shows the empty card INSTEAD.
        // Drawing them together taught a screen that cannot exist — and taught
        // it on the one screen whose lesson is about reading an empty state
        // correctly. `available` follows the selected country chip.
        const available = g.selected === 0;
        const body = available
            ? `<div class="lrn-panel" data-coach="gr-forms">
                <h3>${esc(tx(B("Tax returns", "Tờ khai thuế")))}</h3>
                <div class="lrn-row"><span class="lrn-nm">${esc(tx(B("Personal income tax declaration", "Tờ khai thuế thu nhập cá nhân")))} · 05/KK-TNCN</span></div>
               </div>
               <div class="lrn-grid g2 top" data-coach="gr-grid">${groups}</div>`
            : `<div class="lrn-panel" data-coach="gr-empty">
                <h3>${ic("globe")}${esc(tx(B("Coming soon", "Sắp có")))}</h3>
                <p class="lrn-note">${esc(tx(B(
                    "Government reports for this country are coming soon.",
                    "Các báo cáo cơ quan nhà nước cho quốc gia này sắp có.")))}</p>
                <p class="lrn-note">${esc(tx(B(
                    "It means this country's own payroll module is not installed on this database — not that the filings do not exist. Five countries are in the catalogue, and a country's tiles appear as soon as the module holding its wizard is there.",
                    "Điều đó nghĩa là mô-đun tính lương của quốc gia này chưa được cài trên cơ sở dữ liệu — chứ không phải các biểu mẫu không tồn tại. Danh mục đã có năm quốc gia, và biểu mẫu của một quốc gia sẽ xuất hiện ngay khi mô-đun chứa trình lập báo cáo của nó có mặt.")))}</p>
            </div>`;

        return `
            <div class="lrn-strip" data-coach="gr-head">
                <span class="lrn-chip">${ic("file-text")}${esc(head)}</span>
                <span class="lrn-sub2">${esc(tx(B(
                    "Statutory filings for this company, for one month at a time.",
                    "Các báo cáo bắt buộc của công ty này, theo từng tháng một.")))}</span>
            </div>
            <div class="lrn-tabs" data-coach="gr-countries">${chips}</div>
            ${body}`;
    },

    /* ------------------------------------------------------- Pay Run › Run
       LEARN REFRESH step 2. The scheme-first run (pb_payrun_wizard). The
       product shows ONE step at a time; the replica lays all four out in rail
       order so a lesson can walk them without pretending to compute — every
       section carries the product's own anchor, and the rail says which step
       each one belongs to. Retail's scheme reads a spreadsheet, so the rail
       has four steps; a scheme that does not has three. */
    runpayroll() {
        const pd = PRACTICE.payData;
        const steps = [
            B("Select period", "Chọn kỳ lương"), B("Pay data", "Dữ liệu lương"),
            B("Compute", "Tính lương"), B("Review exceptions", "Soát ngoại lệ"),
        ].map((s, i) => `
            <div class="lrn-wstep ${i === 3 ? "cur" : "done"}">
                <span class="lrn-wdot">${i < 3 ? ic("check") : i + 1}</span><span>${esc(tx(s))}</span>
            </div>`).join("");
        const groups = PRACTICE.schemeGroups.map((g) => {
            const cards = PRACTICE.configs.filter((c) => c.kind === g.kind).map((c) => {
                const meta = N(c.covered) + SP + tx(B("people covered", "người được áp dụng")) + DOT
                    + tx(B("last run", "đợt gần nhất")) + SP + tx(c.last);
                return `<button class="lrn-scard ${c.name === RUN.scheme ? "on" : ""}"
                    aria-pressed="${c.name === RUN.scheme}"><b>${esc(c.name)}</b>
                    <span class="lrn-sub2">${esc(meta)}</span></button>`;
            }).join("");
            return cards ? `<div class="lrn-sgroup"><span class="lrn-sglab">${esc(tx(g.label))}</span>
                <div class="lrn-scards">${cards}</div></div>` : "";
        }).join("");
        const fed = pd.fed.map((c) => `<span class="lrn-chip ok">${ic("check")}${esc(tx(c))}</span>`).join("");
        const coverage = N(pd.fed.length) + SP + tx(B("of", "trên")) + SP + N(pd.fed.length) + SP
            + tx(B("spreadsheet components are fed by this file", "thành phần bảng tính được lấy từ tệp này"))
            + SP + "(" + N(pd.columns) + SP + tx(B("columns read", "cột đã đọc")) + ")";
        const computed = tx(B("Computed", "Đã tính")) + SP + N(RUN.employees) + SP + tx(B("of", "trên")) + SP
            + N(RUN.employees) + SP + tx(B("payslips", "phiếu lương"));
        const netLine = tx(RUN.name) + DOT + tx(B("net total", "tổng thực nhận")) + SP + M(RUN.totalNet);
        const missingHead = N(pd.missing.length) + SP + tx(B(
            "person in the file is not in Payobook yet — they were listed, not paid",
            "người trong tệp chưa có trong Payobook — họ được liệt kê, không được trả lương"));
        const missing = pd.missing.map((n) => `<span class="lrn-chip">${esc(n)}</span>`).join("");
        return `
            <div class="lrn-rail" data-coach="pw-rail">${steps}</div>
            <div class="lrn-panel" data-coach="pw-scheme">
                <h3>${ic("layers")}${esc(tx(B("Pay run for", "Đợt lương cho")))}</h3>
                ${groups}
            </div>
            <div class="lrn-grid g2 top" data-coach="pw-scope">
                <div class="lrn-panel">
                    <h3>${ic("calendar")}${esc(tx(B("Period", "Kỳ lương")))}</h3>
                    <label class="lrn-flabel">${esc(tx(B("Batch name", "Tên đợt")))}</label>
                    <input class="lrn-in" value="${esc(tx(RUN.name))}" readonly="readonly"/>
                    <div class="lrn-kv2"><span>${esc(tx(B("From", "Từ")))}</span><b>${esc(RUN.from)}</b></div>
                    <div class="lrn-kv2"><span>${esc(tx(B("To", "Đến")))}</span><b>${esc(RUN.to)}</b></div>
                    <div class="lrn-kv2"><span>${esc(tx(B("Kind of run", "Loại đợt lương")))}</span><b>${esc(tx(B("Regular", "Thường kỳ")))}</b></div>
                </div>
                <div class="lrn-panel" data-coach="pw-summary">
                    <h3>${ic("target")}${esc(tx(B("Scope", "Phạm vi")))}</h3>
                    <div class="lrn-kv2"><span>${esc(tx(B("Company", "Công ty")))}</span><b>Hoa Sen Retail Co.</b></div>
                    <div class="lrn-kv2"><span>${esc(tx(B("Currency", "Tiền tệ")))}</span><b>VND${SP}·${SP}₫</b></div>
                    <div class="lrn-kv2"><span>${esc(tx(B("Payroll scheme", "Chương trình lương")))}</span><b>${esc(RUN.scheme)}</b></div>
                    <p class="lrn-note">${esc(tx(B(
                        "A draft run will be created and computed — fully reversible. Only the people this scheme pays are affected.",
                        "Một đợt nháp sẽ được tạo và tính — hoàn toàn có thể hoàn tác. Chỉ những người thuộc chương trình lương này bị ảnh hưởng.")))}</p>
                    <button class="lrn-btn pri" data-coach="pw-compute">${ic("play")}${
                        esc(tx(B("Add pay data", "Thêm dữ liệu lương")))}</button>
                </div>
            </div>
            <div class="lrn-grid g2 top">
                <div class="lrn-panel" data-coach="pw-paydata">
                    <h3>${ic("upload")}${esc(tx(B("This month's pay data", "Dữ liệu lương tháng này")))}</h3>
                    <p class="lrn-note">${esc(RUN.scheme)}${SP}${esc(tx(B(
                        "reads 3 pay components from a spreadsheet. Load the file for this period.",
                        "đọc 3 thành phần lương từ một bảng tính. Hãy tải tệp của kỳ này.")))}</p>
                    <div class="lrn-file">${ic("file-text")}<b>${esc(pd.file)}</b></div>
                    <!-- UPDATES P3a (D1): a pay data file is for its pay run only. -->
                    <div data-coach="pw-paymode">
                        <h4>${esc(tx(B("Compute now. Choose what to keep afterwards.", "Tính lương ngay. Chọn thông tin cần giữ lại sau.")))}</h4>
                        <p class="lrn-note">${ic("info")}${esc(tx(B(
                            "The file supplies the figures for this pay run. After calculating the payslips, open Review input changes to check which changes you can keep for later.",
                            "Tệp cung cấp số liệu cho đợt lương này. Sau khi tính phiếu lương, bạn mở Xem lại thay đổi từ tệp để xem những thay đổi nào có thể giữ lại cho kỳ sau.")))}</p>
                    </div>
                    <div class="lrn-strip">
                        <button class="lrn-btn ghost" data-coach="pw-skipsheet">${esc(tx(B("Run without a spreadsheet", "Chạy không cần bảng tính")))}</button>
                        <button class="lrn-btn pri">${esc(tx(B("Continue with this file", "Tiếp tục với tệp này")))}</button>
                    </div>
                </div>
                <div class="lrn-panel" data-coach="pw-coverage">
                    <h3>${ic("check-circle")}${esc(tx(B("Coverage", "Mức bao phủ")))}</h3>
                    <p class="lrn-note">${esc(coverage)}</p>
                    <div class="lrn-strip">${fed}</div>
                </div>
            </div>
            <div class="lrn-panel" data-coach="pw-result">
                <h3>${ic("check-circle")}${esc(computed)}</h3>
                <p class="lrn-note">${esc(netLine)}</p>
                <div class="lrn-statpills" data-coach="pw-pills">
                    <span class="lrn-statpill"><b>${N(RUN.employees)}</b>${esc(tx(B("Payslips", "Phiếu lương")))}</span>
                    <span class="lrn-statpill"><b>${N(RUN.employees)}</b>${esc(tx(B("Computed", "Đã tính")))}</span>
                    <span class="lrn-statpill warn"><b>${N(RUN.needReview)}</b>${esc(T("needReview"))}</span>
                </div>
            </div>
            <div class="lrn-grid g2 top">
                <div class="lrn-panel lrn-warnpanel" data-coach="pw-missing">
                    <h3>${ic("user-plus")}${esc(missingHead)}</h3>
                    <p class="lrn-note">${esc(tx(B(
                        "Nobody is created from a pay data file. Add them first and their pay will come through on the next run.",
                        "Không ai được tạo ra từ tệp dữ liệu lương. Hãy thêm họ trước, lương của họ sẽ có ở đợt kế tiếp.")))}</p>
                    <div class="lrn-strip">${missing}</div>
                    <div class="lrn-strip">
                        <button class="lrn-btn sm">${ic("user-plus")}${esc(tx(B("Add these people", "Thêm những người này")))}</button>
                        <button class="lrn-btn sm ghost">${ic("copy")}${esc(tx(B("Copy names", "Sao chép tên")))}</button>
                    </div>
                </div>
                <div class="lrn-panel" data-coach="pw-exceptions">
                    <h3>${ic("alert-triangle")}${esc(tx(B("These items need a look before approval:",
                                                         "Các mục này cần xem trước khi phê duyệt:")))}</h3>
                    <div class="lrn-row">
                        <span class="lrn-avatar">${esc(initial(PRACTICE.exception.name))}</span>
                        <span><span class="lrn-nm">${esc(PRACTICE.exception.name)}</span><br>
                            <span class="lrn-sub2">${esc(tx(PRACTICE.exception.why))}</span></span>
                    </div>
                </div>
            </div>
            <div class="lrn-strip">
                <button class="lrn-btn pri">${esc(tx(B("Open Payroll →", "Mở bảng lương →")))}</button>
            </div>`;
    },

    /* ------------------------------------------------------ Pay Run › Runs
       The board as the Pay Run hub draws it after the PAYRUN BOARD redesign
       (PbPayruns, payruns.xml): the "This month" hero, the toolbar, three
       lanes whose header IS the numbered step, the cards, and the collapsed
       Rejected list. NAV P3b: the hero's cut-off / pay-day line and each
       open card's checklist with its owners. */
    payruns() {
        const b = PRACTICE.board;
        const live = b.filter((r) => r.col !== "cancel");
        const cols = ["draft", "approval_pending", "done"];
        const inCol = (c) => live.filter((r) => r.col === c);
        const month = live.filter((r) => r.month === "2026-07");
        const drafts = month.filter((r) => r.col === "draft");
        const waiting = month.filter((r) => r.col === "approval_pending");
        const mine = waiting.filter((r) => ROUTE.steps[r.step] && ROUTE.steps[r.step].you);
        const stage = month.length ? Math.min(...month.map((r) => r.col === "draft" ? 2 : r.col === "approval_pending" ? 3 : 4)) : 1;
        const stages = [B("Not started", "Chưa bắt đầu"), B("Drafting", "Đang soạn"), B("In approval", "Đang phê duyệt"),
                        B("Approved", "Đã duyệt"), B("Delivered", "Đã gửi phiếu lương")];
        const journey = stages.map((l, i) => `<div class="lrn-jn ${i + 1 < stage ? "done" : i + 1 === stage ? "now" : ""}">
            <span class="lrn-jdot">${i + 1 < stage ? ic("check") : ""}</span><span>${esc(tx(l))}</span></div>`).join("");
        const phr = (n, one, many) => `<u>${esc(n === 1 ? tx(one) : N(n) + SP + tx(many))}</u>`;
        const parts = [];
        if (drafts.length) parts.push(phr(drafts.length, B("1 is still a draft", "1 vẫn là bản nháp"), B("are still drafts", "vẫn là bản nháp")));
        if (waiting.length) parts.push(phr(waiting.length, B("1 is waiting for a sign-off", "1 đang chờ ký duyệt"), B("are waiting for a sign-off", "đang chờ ký duyệt")));
        const say = `<b>${esc(N(month.length))}${SP}${esc(tx(B("pay runs this month across 2 divisions.", "đợt lương trong tháng này ở 2 bộ phận.")))}</b>${SP}${
            parts.join(SP + esc(tx(B("and", "và"))) + SP)}.`;
        const ask = mine.length
            ? `<div class="lrn-hask amber">● ${esc(tx(B("1 pay run is waiting on you.", "1 đợt lương đang chờ bạn.")))}</div>`
            : `<div class="lrn-hask">● ${esc(tx(B("Nothing is waiting on you.", "Không có gì đang chờ bạn.")))}</div>`;
        const net = month.reduce((t, r) => t + r.net, 0);
        const people = month.reduce((t, r) => t + r.employees, 0);
        const hero = `
            <div class="lrn-rhero" data-coach="pk-kpis">
                <div>
                    <div class="lrn-heye">${ic("calendar")}${SP}${esc(tx(B("This month", "Tháng này")))}</div>
                    <div class="lrn-hmonth">${esc(tx(RUN.period))}</div>
                    <div class="lrn-kper">${esc(RUN.from)}${SP}–${SP}${esc(RUN.to)}</div>
                    ${PRACTICE.boardDeadline ? `<div class="lrn-kper" data-coach="pk-deadline">${ic("clock")}${SP}<b>${esc(tx(PRACTICE.boardDeadline))}</b></div>` : ""}
                    <div class="lrn-journey">${journey}</div>
                    <div class="lrn-kper"><b>${esc(tx(B("Stage", "Giai đoạn")))}${SP}${stage}${SP}${esc(tx(B("of 5", "/ 5")))}${SP}·${SP}${esc(tx(stages[stage - 1]))}</b>${SP}${
                        esc(tx(B("The month moves when its slowest run does.", "Tháng chỉ tiến lên khi đợt lương chậm nhất tiến lên.")))}</div>
                </div>
                <div><div class="lrn-hsay">${say}</div>${ask}</div>
                <div>
                    <div class="lrn-heye">${esc(tx(B("Net pay this month", "Thực nhận tháng này")))}</div>
                    <div class="lrn-hbig lrn-money">${esc(M(net))}</div>
                    <div class="lrn-hmeta">${esc(N(people))}${SP}${esc(tx(B("people", "người")))}${SP}·${SP}${esc(N(month.length))}${SP}${esc(tx(B("pay runs", "đợt lương")))}</div>
                    <button class="lrn-btn pri" data-coach="pk-hero-next">${ic("inbox")}${esc(tx(B("Open the approval", "Mở phê duyệt")))}</button>
                </div>
            </div>`;
        const lanes = cols.map((col) => {
            const rows = inCol(col);
            const num = String(cols.indexOf(col) + 1).padStart(2, "0");
            const tone = col === "approval_pending" ? "waiting" : col === "done" ? "done" : "draft";
            let flag = "";
            if (col === "draft" && rows.some((r) => r.sentBack)) flag = `<span class="lrn-lflag">${ic("undo")}${esc(tx(B("1 sent back to be fixed", "1 bị trả lại để sửa")))}</span>`;
            else if (col === "approval_pending" && mine.length) flag = `<span class="lrn-lflag">${ic("alert-triangle")}${esc(tx(B("1 is waiting on you", "1 đang chờ bạn")))}</span>`;
            else if (col === "done" && rows.some((r) => !r.paid)) flag = `<span class="lrn-lflag indigo">${esc(tx(B("1 approved, not paid yet", "1 đã duyệt, chưa chi trả")))}</span>`;
            else flag = `<span class="lrn-lhint">${esc(tx(col === "draft"
                ? B("Still being prepared. Submit when the figures are right.", "Đang được chuẩn bị. Gửi đi khi số liệu đã đúng.")
                : col === "approval_pending" ? B("With the people on its sign-off route.", "Đang ở chỗ những người trong tuyến ký duyệt.")
                : B("Approved. Pay, deliver payslips and post journals from here.", "Đã duyệt. Chi trả, gửi phiếu lương và ghi sổ từ đây.")))}</span>`;
            const count = N(rows.length) + SP + tx(rows.length === 1 ? B("pay run", "đợt lương") : B("pay runs", "đợt lương"));
            let body = "";
            if (col === "done") {
                const months = [...new Set(rows.map((r) => r.month))];
                body = months.map((m) => {
                    const mr = rows.filter((r) => r.month === m);
                    return `<div class="lrn-mdiv">${esc(tx(mr[0].monthLabel))}${SP}·${SP}${esc(N(mr.length))}${SP}${esc(tx(B("run", "đợt")))}<span class="lrn-mnet">${esc(M(mr.reduce((t, r) => t + r.net, 0)))}</span></div>${
                        mr.map(runCard).join("")}`;
                }).join("");
            } else {
                body = rows.map(runCard).join("");
            }
            return `<div class="lrn-kcol">
                <div class="lrn-lh ${tone}" data-coach="pk-steps"><div class="lrn-lh-row"><span class="lrn-lnum">${num}</span>${
                    esc(tx(STATUS_LABELS.payrun[col].l))}<span class="lrn-lcount">${esc(count)}</span></div>${flag}</div>
                ${body}
            </div>`;
        }).join("");
        const rejected = b.filter((r) => r.col === "cancel").map((r) => `
            <div class="lrn-row">
                <span class="lrn-kmono">${esc(monoOf(tx(r.division)))}</span>
                <span><span class="lrn-nm">${esc(tx(r.name))}</span><br>
                    <span class="lrn-sub2">${esc(tx(r.reason))}</span></span>
                <span class="lrn-rr">${statusChip("payrun", "cancel")}</span>
            </div>`).join("");
        return `
            <div class="lrn-strip">
                <button class="lrn-btn" data-coach="pk-run">${ic("zap")}${esc(T("runPayroll"))}</button>
            </div>
            ${hero}
            <!-- FILTER wave 5 (2026-10-31): the shared filter panel replaced
                 the months switch, the division chips and the board's search.
                 View tabs, the Filters button that opens the left panel
                 (Where it is, Pay period ends, Division), and the search. The
                 lane headers and the sentence above still narrow the board. -->
            <div class="lrn-strip" data-coach="pk-divchips">
                <span class="lrn-chip b">${esc(tx(B("All pay runs", "Tất cả đợt lương")))}</span>
                <span class="lrn-chip">${esc(tx(B("Waiting on me", "Đang chờ tôi")))}</span>
                <span class="lrn-chip">${esc(tx(B("This month", "Tháng này")))}</span>
                <span class="lrn-chip">${ic("sliders")}${esc(tx(B("Filters", "Bộ lọc")))}</span>
                <span class="lrn-chip">${ic("search")}${esc(tx(B("Find a pay run", "Tìm một đợt lương")))}</span>
            </div>
            <div class="lrn-kanban" data-coach="pk-tabs">${lanes}</div>
            <div class="lrn-panel" data-coach="pk-rejected">
                <h3>${ic("x")}${esc(tx(B("Rejected pay runs", "Đợt lương bị từ chối")))}<span class="lrn-tabn">${
                    N(b.filter((r) => r.col === "cancel").length)}</span></h3>
                <div class="lrn-rows">${rejected}</div>
            </div>
            <div class="lrn-panel" data-coach="rep-pipeline">
                <h3>${ic("git-branch")}${esc(tx(B("How a run travels", "Một đợt lương đi thế nào")))}</h3>
                ${pipeHTML("payrun", 1)}
                <p class="lrn-note">${esc(tx(B(
                    "Open a run and its own page says the same in one sentence: “Pay run approval — now with Đặng Thu Hà for HR lead review”.",
                    "Mở một đợt lương và trang của nó nói điều đó trong một câu: “Pay run approval — đang ở Đặng Thu Hà, bước Trưởng nhân sự soát xét”.")))}</p>
            </div>`;
    },

    /* --------------------------------------------------- Pay Run › Payslips
       PayslipReview (pb_payslip_review): the run picker, five numbers, the
       numbered steps, the list, and one payslip open beside it. */
    payslips() {
        const t = PRACTICE.slipTotals;
        const slips = PRACTICE.slips;
        const steps = stepButtons([
            { label: STATUS_LABELS.payslip.draft.l, count: 0 },
            { label: STATUS_LABELS.payslip.verify.l, count: t.count },
            { label: STATUS_LABELS.payslip.done.l, count: 0 },
        ], B("payslips", "phiếu lương"));
        const list = slips.map((s) => `
            <div class="lrn-row ${s.sel ? "on" : ""}">
                <span class="lrn-avatar">${esc(initial(s.emp.name))}</span>
                <span><span class="lrn-nm">${esc(s.emp.name)}</span><br>
                    <span class="lrn-sub2">${esc(s.emp.code)}</span></span>
                <span class="lrn-rr">${statusChip("payslip", s.state)}
                    <b class="lrn-money">${esc(M(s.net))}</b></span>
            </div>`).join("");
        // A payslip's own stepper — Draft, Waiting for approval, Done — read
        // from the SELECTED slip, so it cannot disagree with the row that is
        // highlighted. There is no button on it: a payslip moves with its run.
        const chain = ["draft", "verify", "done"];
        const cur = Math.max(0, chain.indexOf((slips.find((x) => x.sel) || slips[0]).state));
        const flow = chain.map((c, i) => `
            <div class="lrn-st ${i < cur ? "done" : ""}${SP}${i === cur ? "cur" : ""}"
                >${esc(tx(STATUS_LABELS.payslip[c].l))}</div>`).join("");
        return `
            <div class="lrn-strip">
                <select class="lrn-in" data-coach="ps-runsel">
                    <option>${esc(tx(RUN.name))}</option>
                    <option>${esc(tx(FNB.name))}</option>
                    <option>${esc(tx(B("Retail — June 2026", "Bán lẻ — Tháng 6/2026")))}</option>
                </select>
            </div>
            <div class="lrn-grid g5" data-coach="ps-kpis">
                ${kpiTile("receipt", "", N(t.count), B("Payslips", "Phiếu lương"))}
                ${kpiTile("alert-triangle", "", N(t.flagged), B("Need review", "Cần xem xét"))}
                ${kpiTile("pause", "", N(t.held), B("On hold", "Đang giữ lương"))}
                ${kpiTile("calculator", "", M(t.gross), B("Gross total", "Tổng thu nhập"))}
                ${kpiTile("trending-up", "pos", M(t.net), B("Net total", "Tổng thực nhận"))}
            </div>
            <div class="lrn-steps" data-coach="ps-chips">${steps}</div>
            <!-- FILTER wave 5 (2026-10-31): the shared filter panel for the
                 run picked above. View tabs, the Filters button that opens the
                 left panel (Where it is, Review, Department), and the search.
                 The steps above still pick a step. -->
            <div class="lrn-strip" data-coach="ps-filters">
                <span class="lrn-chip b">${esc(tx(B("All in this run", "Tất cả trong đợt này")))}</span>
                <span class="lrn-chip a">${esc(tx(B("Need review", "Cần xem xét")))}</span>
                <span class="lrn-chip">${esc(tx(B("Waiting for approval", "Đang chờ phê duyệt")))}</span>
                <span class="lrn-chip">${ic("sliders")}${esc(tx(B("Filters", "Bộ lọc")))}</span>
                <span class="lrn-chip">${ic("search")}${esc(tx(B("Search a name, payslip number or employee code…", "Tìm tên, số phiếu lương hoặc mã nhân viên…")))}</span>
            </div>
            <div class="lrn-grid g2 top">
                <div class="lrn-panel">
                    <h3>${ic("users")}${esc(tx(B("Payslips in this run", "Phiếu lương trong đợt này")))}</h3>
                    <div class="lrn-rows" data-coach="ps-list">${list}</div>
                </div>
                <div class="lrn-panel" data-coach="ps-detail">
                    <h3>${ic("receipt")}${esc(CASE.emp.mai.name)}${SP}·${SP}${esc(CASE.emp.mai.code)}</h3>
                    <div class="lrn-kv2"><span>${esc(tx(B("Net pay", "Lương thực nhận")))}</span>
                        <b class="lrn-money">${esc(M(CASE.emp.mai.netJul))}</b></div>
                    <div class="lrn-status" data-coach="ps-status">${flow}</div>
                    <h4>${esc(tx(B("Salary breakdown", "Chi tiết lương")))}</h4>
                    <div data-coach="ps-breakdown">${calcHTML()}</div>
                </div>
            </div>`;
    },

    /* ----------------------------------------------------- Pay Run › Import
       The Import lens (pb_import import.xml): the numbers row, "Load this
       period's pay data", the setup tiles, the six-step pipeline and the
       recent batches. There is no confidence score here — the old replica
       drew one the product does not have. */
    import() {
        const k = PRACTICE.importKpis;
        const pipe = stepButtons(PRACTICE.importPipe.map((p) => ({ label: p.label, count: p.count })),
                                 B("batches", "đợt"));
        // LEARNREV P5a: the real list has a header row (Batch … Status); the
        // practice copy says the same two words (replica truth gate).
        const batches = `
            <div class="lrn-row">
                <span class="lrn-sub2">${esc(tx(B("Batch", "Đợt")))}</span>
                <span class="lrn-rr lrn-sub2">${esc(tx(B("Status", "Trạng thái")))}</span>
            </div>` + PRACTICE.importBatches.map((b) => `
            <div class="lrn-row">
                <span><span class="lrn-nm">${esc(tx(b.name))}</span><br>
                    <span class="lrn-sub2">${N(b.rows)}${SP}${esc(tx(B("rows", "dòng")))}</span></span>
                <span class="lrn-rr">${statusChip("importbatch", b.state)}</span>
            </div>`).join("");
        const tiles = [
            ["plug", B("Load From Connected System", "Tải từ hệ thống đã kết nối")],
            ["grid", B("Set up columns from Excel", "Thiết lập cột từ Excel")],
            // UPDATES P3a — the old employee import is retired; the tile opens Updates.
            ["users", B("Update employees from a sheet", "Cập nhật nhân viên từ bảng tính")],
            ["layers", B("Set up a scheme from a file", "Thiết lập chương trình lương từ tệp")],
        ].map(([icon, label]) => `<button class="lrn-btn sm">${ic(icon)}${esc(tx(label))}</button>`).join("");
        return `
            <div class="lrn-grid g4" data-coach="im-kpis">
                ${kpiTile("database", "", N(k.batches), B("Import batches", "Đợt nhập liệu"))}
                ${kpiTile("check-circle", "pos", N(k.done), B("Completed", "Hoàn tất"))}
                ${kpiTile("clock", "", N(k.inProgress), B("In progress", "Đang xử lý"))}
                ${kpiTile("alert-triangle", "warn", N(k.errors), B("With errors", "Có lỗi"))}
            </div>
            <div class="lrn-herocta" data-coach="im-cta">
                ${ic("upload")}
                <span><b>${esc(tx(B("Load this period's pay data", "Tải dữ liệu lương của kỳ này")))}</b><br>
                    <span class="lrn-sub2">${esc(tx(B(
                        "A guided flow — upload your file, review matches, fix any issues, then commit. The tiles below set a scheme up; this one runs a period.",
                        "Luồng có hướng dẫn — tải tệp lên, soát các dòng khớp, sửa lỗi, rồi ghi vào hệ thống. Các ô bên dưới dùng để thiết lập chương trình lương; ô này dùng cho một kỳ.")))}</span></span>
                <button class="lrn-btn pri">${esc(T("startImport"))}</button>
            </div>
            <div class="lrn-strip" data-coach="im-launches">${tiles}</div>
            <div class="lrn-panel">
                <h3>${ic("git-branch")}${esc(tx(B("Where every import batch is", "Mỗi đợt nhập đang ở đâu")))}</h3>
                <div class="lrn-steps" data-coach="im-pipe">${pipe}</div>
            </div>
            <div class="lrn-panel">
                <h3>${ic("clock")}${esc(tx(B("Recent batches", "Đợt nhập gần đây")))}</h3>
                <!-- FILTER W6 (2026-10-31): the shared filter panel over the
                     batches. View tabs, a Filters button that opens the left
                     panel, the search, and the applied filters as chips. -->
                <div class="lrn-strip" data-coach="im-filters">
                    <span class="lrn-chip b">${esc(tx(B("All batches", "Tất cả các đợt")))}</span>
                    <span class="lrn-chip">${esc(tx(B("Needs attention", "Cần xử lý")))}</span>
                    <span class="lrn-chip">${esc(tx(B("In progress", "Đang xử lý")))}</span>
                    <span class="lrn-chip">${ic("sliders")}${esc(tx(B("Filters", "Bộ lọc")))}</span>
                    <span class="lrn-chip">${ic("search")}${esc(tx(B("Search by batch, file, pay scheme or connected system…", "Tìm theo đợt, tệp, chương trình lương hoặc hệ thống đã kết nối…")))}</span>
                </div>
                <div class="lrn-rows" data-coach="im-batches">${batches}</div>
            </div>`;
    },

    /* ---------------------------------------------- Import wizard (flow)
       pb_import_wizard's four steps — Source & file · Review & match ·
       Validate · Commit — drawn stacked, standing on Validate. */
    importwizard() {
        const w = PRACTICE.wizard;
        const steps = [
            B("Source & file", "Nguồn & tệp"), B("Review & match", "Soát & khớp"),
            B("Validate", "Kiểm tra"), B("Commit", "Ghi vào hệ thống"),
        ].map((s, i) => `
            <div class="lrn-wstep ${i === 2 ? "cur" : i < 2 ? "done" : ""}">
                <span class="lrn-wdot">${i + 1}</span><span>${esc(tx(s))}</span>
            </div>`).join("");
        // ONE ROW IS REPAIRABLE BY TYPING, and it is the row whose cell could
        // not be read. The other one is a duplicate, which no amount of typing
        // fixes — that asymmetry is the product's, and drawing a field on both
        // would teach that every flagged row has an answer you can type.
        const errs = w.errorRows.map((r) => {
            const fix = r.fix
                ? inputRow("rep-impfix",
                           B("Overtime amount", "Số tiền tăng ca"),
                           B("Type the amount from the file",
                             "Nhập số tiền theo tệp"))
                : "";
            const matchAttr = r.fix ? ATTR_IMPMATCH : "";
            return `
            <div class="lrn-err">
                <span><span class="lrn-nm">${esc(r.name)}</span>
                    <span class="lrn-faint">${esc(r.code)}</span><br>
                    <span class="lrn-sub2">${esc(tx(r.why))}</span>
                    ${fix}</span>
                <span class="lrn-rr">
                    <button class="lrn-btn sm" ${matchAttr}>${esc(T("match"))}</button>
                    <button class="lrn-btn sm ghost">${esc(T("retry"))}</button>
                    <button class="lrn-btn sm ghost">${esc(T("skip"))}</button>
                </span>
            </div>`;
        }).join("");

        return `
            <div class="lrn-rail" data-coach="iw-steps">${steps}</div>
            <div class="lrn-grid g2 top">
                <div class="lrn-panel" data-coach="iw-source">
                    <h3>${ic("database")}${esc(tx(B("Source", "Nguồn")))}</h3>
                    <div class="lrn-seg">
                        <button aria-pressed="true">${esc(tx(B("File upload", "Tải tệp lên")))}</button>
                        <button aria-pressed="false">${esc(tx(B("Connector", "Đầu nối")))}</button>
                    </div>
                    <label class="lrn-flabel">${esc(tx(B("Formula configuration", "Cấu hình công thức")))}</label>
                    <select class="lrn-in"><option>${esc(RUN.config)}</option></select>
                </div>
                <div class="lrn-panel">
                    <h3>${ic("calendar")}${esc(tx(B("Period & file", "Kỳ & tệp")))}</h3>
                    <div class="lrn-kv2"><span>${esc(tx(B("From", "Từ")))}</span><b>${esc(RUN.from)}</b></div>
                    <div class="lrn-kv2"><span>${esc(tx(B("To", "Đến")))}</span><b>${esc(RUN.to)}</b></div>
                    <div class="lrn-kv2"><span>${esc(tx(B("Standard working days", "Ngày công chuẩn")))}</span><b>22</b></div>
                    <p class="lrn-note">${esc(tx(B(
                        "Working days a full month is paid against. Drop it for a month with public holidays.",
                        "Số ngày công mà một tháng đủ được tính lương theo. Giảm xuống cho tháng có ngày nghỉ lễ.")))}</p>
                </div>
            </div>
            <div class="lrn-statpills" data-coach="iw-review">
                <span class="lrn-statpill"><b>${N(w.rows)}</b>${esc(tx(B("Rows loaded", "Dòng đã nạp")))}</span>
                <span class="lrn-statpill"><b>${N(w.matched)}</b>${esc(tx(B("Matched", "Đã khớp")))}</span>
                <span class="lrn-statpill"><b>${N(w.newEmployees)}</b>${esc(tx(B("New employees", "Nhân viên mới")))}</span>
                <span class="lrn-statpill warn"><b>${N(w.errors)}</b>${esc(tx(B("Need attention", "Cần xử lý")))}</span>
            </div>
            <div class="lrn-panel">
                <h3>${ic("alert-triangle")}${esc(tx(B(
                    "Resolve these before committing", "Xử lý các mục này trước khi ghi vào hệ thống")))}</h3>
                <div class="lrn-rows" data-coach="iw-fixrows">${errs}</div>
            </div>
            <div class="lrn-strip">
                <button class="lrn-btn pri" data-coach="iw-commit">${ic("check")}${esc(T("commitImport"))}</button>
                <span class="lrn-note">${esc(tx(B(
                    "Nothing is written until you press this. When your company's approval route covers pay data, the same button reads “Send for approval”.",
                    "Chưa gì được ghi cho tới khi bạn bấm nút này. Khi lộ trình phê duyệt của công ty bạn áp cho dữ liệu lương, chính nút này sẽ hiện “Gửi đi duyệt”.")))}</span>
            </div>
            <div class="lrn-statpills" data-coach="iw-outcome">
                <span class="lrn-statpill"><b>${N(w.outcome.employees)}</b>${esc(tx(B("Employees created", "Nhân viên đã tạo")))}</span>
                <span class="lrn-statpill"><b>${N(w.outcome.payslips)}</b>${esc(tx(B("Payslips created", "Phiếu lương đã tạo")))}</span>
            </div>`;
    },

    /* ------------------------------------------ Settings › Formula Engine
       Formula Studio as it is today (pb_formula_studio studio.xml): the
       configuration switcher, its stage and the button that moves it on, the
       six views (Cards · Grid · Test · Compare · Health · Settings) and Tools.
       Simulate is no longer a header button — it lives in Tools → Analyze,
       drawn here as the practice panel it opens. The anchors fs-config,
       fs-views, fs-command, fs-components, fs-formula, fs-namesletters,
       fs-deps and fs-preview are the Studio's own. */
    formula() {
        const c = PRACTICE.config;
        const cfgName = c.code + DOT + c.version;
        /* SPOTLIGHT (pb_formula_studio, 2026-10-11): the list steps back from
           everything not connected to the open component — teal rail feeds
           in, pink rail goes out, the rest faded. Same classes as the product
           (dep / use / quiet) so the look is maintained in one place here. */
        const rel = (k) => k.code === c.selected ? "on"
            : c.dependsOn.includes(k.code) ? "dep"
            : c.usedBy.includes(k.code) ? "use" : "quiet";
        const comps = c.components.map((k) => `
            <div class="lrn-row ${rel(k)}">
                <span class="lrn-avatar">${esc(k.l)}</span>
                <span><span class="lrn-nm">${esc(k.code)}</span><br>
                    <span class="lrn-sub2">${esc(tx(k.label))}</span></span>
                <span class="lrn-rr">${k.value === undefined ? ""
                    : `<b class="lrn-money">${P(k.value)}</b>`}
                    <span class="lrn-chip ${CHIP_TONE[k.kind]}"
                        >${esc(tx(KIND_LABEL[k.kind]))}</span></span>
            </div>`).join("");

        const formula = c.formula.map((line) => `
            <div class="lrn-strip">${line.map((tok) =>
                `<span class="lrn-chip ${CHIP_TONE[tok.k]}">${esc(tok.t)}</span>`).join("")}</div>`
        ).join("");

        const preview = c.preview.map((r) => `
            <div class="lrn-cr ${r.tot ? "tot" : ""}"><span>${esc(r.code)}</span>
                <b>${r.neg ? "−" : ""}${esc(M(r.v))}</b></div>`).join("");
        const previewFor = CASE.emp.mai.name + DOT + tx(RUN.period);
        const dependsOn = c.dependsOn.join(DOT);
        const usedBy = c.usedBy.join(DOT);
        const views = [B("Cards", "Thẻ"), B("Grid", "Lưới"), B("Test", "Kiểm thử"), B("Compare", "So sánh"),
                       B("Health", "Sức khoẻ"), B("Settings", "Cài đặt")].map((v, i) =>
            `<button aria-pressed="${i === 0}">${esc(tx(v))}</button>`).join("");
        const analyze = [B("Execution replay", "Phát lại lần tính"), B("What-if", "Giả định"),
                         B("Dependency map", "Bản đồ phụ thuộc"), B("Simulate", "Mô phỏng"),
                         B("Offer calculator", "Tính thử mức lương đề nghị")].map((a, i) =>
            `<span class="lrn-chip ${i === 3 ? "b" : ""}">${esc(tx(a))}</span>`).join("");
        const stages = ["draft", "testing", "validated", "active"].map((s, i) =>
            `<span class="lrn-chip ${i === 3 ? "ok" : ""}">${esc(tx(STAGE[s]))}</span>`).join(ARROW);

        return `
            <div class="lrn-strip">
                <button class="lrn-btn" data-coach="fs-config">${ic("grid")}${esc(cfgName)}</button>
                <span class="lrn-chip ok" data-coach="rep-fs-stage">${ic("check-circle")}${esc(tx(STAGE.active))}</span>
                <div class="lrn-seg" data-coach="fs-views">${views}</div>
                <button class="lrn-btn ghost" data-coach="fs-command">${ic("search")}${
                    esc(tx(B("Tools", "Công cụ")))}</button>
            </div>
            <div class="lrn-grid g2 top">
                <div class="lrn-panel">
                    <h3>${ic("git-branch")}${esc(tx(B("How a configuration goes live", "Một cấu hình đi vào hoạt động thế nào")))}</h3>
                    <div class="lrn-strip">${stages}</div>
                    <p class="lrn-note">${esc(tx(B(
                        "The button beside the name moves it on: Start testing, then Validate, then Activate. The stage badge opens Put it back to draft, and Retire this configuration — or Propose retiring it, when retiring needs a sign-off.",
                        "Nút bên cạnh tên đưa nó đi tiếp: Bắt đầu thử nghiệm, rồi Xác thực, rồi Kích hoạt. Huy hiệu giai đoạn mở ra Đưa về bản nháp, và Ngừng sử dụng cấu hình này — hoặc Đề xuất ngừng sử dụng, khi việc ngừng cần được phê duyệt.")))}</p>
                </div>
                <div class="lrn-panel" data-coach="rep-fs-tools">
                    <h3>${ic("search")}${esc(tx(B("Tools → Analyze", "Công cụ → Phân tích")))}</h3>
                    <div class="lrn-strip">${analyze}</div>
                    <p class="lrn-note">${esc(tx(B(
                        "Tools opens every tool in one place (Ctrl or Cmd + K). Simulate runs this configuration against last period's real payslips before it goes live.",
                        "Công cụ mở mọi công cụ ở cùng một chỗ (Ctrl hoặc Cmd + K). Mô phỏng chạy cấu hình này trên phiếu lương thật của kỳ trước, trước khi nó được đưa vào dùng.")))}</p>
                </div>
            </div>
            <div class="lrn-fsrow">
                <div class="lrn-panel" data-coach="fs-components">
                    <h3>${ic("layers")}${esc(tx(B("Components", "Thành phần")))}<button class="lrn-fsfold" aria-label="${
                        esc(tx(B("Collapse Components", "Thu gọn Thành phần")))}">${ic("chevron-left")}</button></h3>
                    <div class="lrn-fsfocus" data-coach="fs-focus">
                        <span class="lrn-fskey"><i class="in"></i>${esc(tx(B("feeds in", "đầu vào")))}<i class="out"></i>${esc(tx(B("uses it", "dùng nó")))}</span>
                        <div class="lrn-seg">
                            <button aria-pressed="true">${esc(tx(B("All", "Tất cả")))}</button>
                            <button aria-pressed="false">${esc(tx(B("Related", "Liên quan")))}</button>
                        </div>
                    </div>
                    <div class="lrn-rows">${comps}</div>
                </div>
                <div class="lrn-fsgrip" data-coach="fs-resize" role="separator" aria-orientation="vertical"
                    aria-label="${esc(tx(B("Resize Components panel", "Đổi độ rộng khung Thành phần")))}"><span></span></div>
                <div class="lrn-panel" data-coach="fs-formula">
                    <h3>${ic("calculator")}${esc(c.selected)}</h3>
                    <div class="lrn-seg" data-coach="fs-namesletters">
                        <button aria-pressed="true">${esc(tx(B("Names", "Tên")))}</button>
                        <button aria-pressed="false">${esc(tx(B("Letters", "Chữ cái")))}</button>
                    </div>
                    ${formula}
                    <div class="lrn-kv2 lrn-fsdep in" data-coach="fs-deps">
                        <span><i></i>${esc(tx(B("Feeds from", "Lấy từ")))}</span>
                        <b>${esc(dependsOn)}</b>
                    </div>
                    <div class="lrn-kv2 lrn-fsdep out">
                        <span><i></i>${esc(tx(B("Goes into", "Đi vào")))}</span>
                        <b>${esc(usedBy)}</b>
                    </div>
                </div>
                <div class="lrn-fsgrip" role="separator" aria-orientation="vertical"
                    aria-label="${esc(tx(B("Resize Live preview panel", "Đổi độ rộng khung Xem trước trực tiếp")))}"><span></span></div>
                <div class="lrn-panel" data-coach="fs-preview">
                    <h3>${ic("eye")}${esc(tx(B("Live preview", "Xem trước trực tiếp")))}<button class="lrn-fsfold" aria-label="${
                        esc(tx(B("Collapse Live preview", "Thu gọn Xem trước trực tiếp")))}">${ic("chevron-right")}</button></h3>
                    <p class="lrn-note">${esc(previewFor)}</p>
                    <div class="lrn-calc">${preview}</div>
                </div>
            </div>`;
    },

    /* ------------------------------------------------------------ Settings
       SETTINGSFLOW P5 — the guided main Settings (pb_settings
       settings_studio.js), in Later on: the switch and the page title on top;
       the rail on the left (Find a setting, At a glance, then each group's
       steps in the product's words); At a glance in the middle (its three
       numbers, the step that needs attention, one tile per menu with its own
       Settings); the Workspace card on the right. A step or tile the practice
       company has a replica for opens it; the rest are drawn quiet. */
    hub_settings() {
        const hub = MENU.find((h) => h.key === "settings");
        const st = PRACTICE.settings;
        const steps = setSteps(hub);
        const groups = hub.lenses.map((g) => {
            const rows = (g.cats || []).map((c) => setRailRow(hub, g, c, "", "")).join("");
            return `<span class="lrn-zeyebrow lrn-zsetgh">${esc(tx(g.label))}</span>${rows}`;
        }).join("");
        const working = steps.length - 1;
        const nums = [[working, B("settings working", "cài đặt đang hoạt động"), ""],
                      [1, B("need attention", "cần xem"), "warn"],
                      [st.tiles.length, B("menus with their own Settings", "menu có Cài đặt riêng"), ""]]
            .map(([n, label, tone]) => `<div class="lrn-panel lrn-zsetnum ${tone}"><b>${esc(N(n))}</b><span class="lrn-sub2">${
                esc(tx(label))}</span></div>`).join("");
        const failed = N(st.warn.count) + SP + tx(B("failed this week", "email lỗi trong tuần này"));
        const tiles = st.tiles.map((t) => {
            const ring = t.of ? setRing(t.done, t.of) : setRing(1, 1);
            const words = t.of ? setNeededWords(t.done, t.of) : tx(B("Set up", "Đã thiết lập"));
            const attr = t.screen ? navAttr(t.screen)
                : quietAttr(tx(t.name) + " › " + tx(B("Settings", "Cài đặt")));
            return `<button class="lrn-ztile lrn-zsettile ${t.screen ? "" : "quiet"}" ${attr}>${ring}<span><b>${
                esc(tx(t.name))}</b><br><span class="lrn-sub2">${esc(words)}</span></span>${ic("chevron-right")}</button>`;
        }).join("");
        const summary = N(steps.length) + SP + tx(B("settings", "cài đặt")) + DOT + N(1) + SP + tx(B("need attention", "cần xem"));
        return `
            <div class="lrn-zset" data-coach="rep-settings">
                ${setTop(false)}
                <div class="lrn-zbp">
                    <nav class="lrn-zbprail lrn-zsetrail">
                        ${setFind()}
                        <button class="lrn-zrailrow cur"><span class="lrn-wdot">${ic("eye")}</span><span><b>${
                            esc(tx(B("At a glance", "Tổng quan")))}</b></span></button>
                        ${groups}
                    </nav>
                    <div class="lrn-zbpmain">
                        <div class="lrn-zeyebrow">${esc(tx(B("At a glance", "Tổng quan")))}</div>
                        <h3 class="lrn-zsetq">${esc(tx(B("What needs you, and where is everything?", "Điều gì cần bạn, và mọi thứ nằm ở đâu?")))}</h3>
                        <p class="lrn-note">${esc(tx(B("Workspace settings here; each area keeps its own.", "Cài đặt chung ở đây; mỗi khu vực có cài đặt riêng.")))}</p>
                        <div class="lrn-zsetnums">${nums}</div>
                        <div class="lrn-zsetwarn">${ic("alert-triangle")}<span><b>${esc(tx(st.warn.step))}</b>:${SP}${esc(failed)}</span>
                            <button class="lrn-btn sm quiet" ${quietAttr(tx(hub.label) + " › " + tx(B("System", "Hệ thống")) + " › " + tx(st.warn.step))}>${
                                esc(tx(B("Fix it", "Sửa ngay")))}</button></div>
                        <div class="lrn-zeyebrow">${esc(tx(B("Each menu's own Settings", "Cài đặt riêng của từng menu")))}</div>
                        <div class="lrn-ztiles">${tiles}</div>
                    </div>
                    <aside class="lrn-panel lrn-zpay">
                        <div class="lrn-zeyebrow">${esc(tx(B("Workspace", "Không gian làm việc")))}</div>
                        <b>Hoa Sen Retail Co.</b>
                        <span class="lrn-sub2">${esc(summary)}</span>
                        <span class="lrn-zsetwarnline">${ic("alert-triangle")}${esc(tx(st.warn.step))}</span>
                    </aside>
                </div>
            </div>`;
    },

    /* ------------------------------------------- Settings · First time
       SETTINGSFLOW P5 — the mode a new company opens in (P4, ledger
       SF-R14): the meter "n of m needed done" beside the switch; the rail's
       three groups (Needed first, Ready with defaults folded behind "Show 16
       more", Finish); the step that is still needed in the middle, with
       This is right (it has no data rule) and "Next: …" in its footer. The
       product shows Check and go live as the rail's last step and its done
       card after Go live; a replica screen has no state behind it, so the
       side column draws both at once and says which is which: Go live grey
       with its reason, and the card it ends on, under "After Go live".
       Nothing here saves anything. */
    hub_settings_first() {
        const hub = MENU.find((h) => h.key === "settings");
        const f = PRACTICE.settings.first;
        const steps = setSteps(hub);
        const needed = steps.filter((x) => x.c.needed);
        const isDone = (x) => f.done.includes(x.c.key);
        const done = needed.filter(isDone).length;
        const rest = steps.length - needed.length;
        const open = needed.find((x) => x.c.key === f.open);
        const next = needed[needed.indexOf(open) + 1];
        const rows = needed.map((x) => setRailRow(hub, x.g, x.c,
            x === open ? "cur" : isDone(x) ? "done" : "",
            isDone(x) ? B("Done", "Xong") : B("Needed first", "Cần làm trước"))).join("");
        const sideRows = needed.map((x) => `<div class="lrn-zsetcheck ${isDone(x) ? "ok" : ""}">${
            isDone(x) ? ic("check-circle") : RING_EMPTY}<span>${esc(tx(x.c.label))}</span><span class="lrn-chip ${
            isDone(x) ? "ok" : "warn"}">${esc(tx(isDone(x) ? B("Done", "Xong") : B("To do", "Cần làm")))}</span></div>`).join("");
        const missing = needed.filter((x) => !isDone(x)).map((x) => tx(x.c.label)).join(", ");
        const openCard = tx(B("Open", "Mở")) + SP + tx(open.c.card || open.c.label);
        return `
            <div class="lrn-zset" data-coach="rep-settings">
                ${setTop(true, setNeededWords(done, needed.length))}
                <div class="lrn-zbp">
                    <nav class="lrn-zbprail lrn-zsetrail">
                        <div class="lrn-zsetgroup" data-coach="rep-set-needed">
                            <span class="lrn-zeyebrow lrn-zsetgh">${esc(tx(B("Needed first", "Cần làm trước")))}${DOT}${
                                esc(setOf(done, needed.length))}</span>
                            ${rows}
                        </div>
                        <span class="lrn-zeyebrow lrn-zsetgh">${esc(tx(B("Ready with defaults", "Sẵn sàng với mặc định")))}${DOT}${esc(N(rest))}</span>
                        <button class="lrn-btn sm ghost lrn-zsetmore" data-coach="rep-set-more">${ic("chevron-down")}${
                            esc(setCount(B("Show {n} more", "Hiện thêm {n}"), rest))}</button>
                        <span class="lrn-zeyebrow lrn-zsetgh">${esc(tx(B("Finish", "Hoàn tất")))}</span>
                        <div class="lrn-zrailrow"><span class="lrn-wdot">${ic("check-circle")}</span><span><b>${
                            esc(tx(B("Check and go live", "Kiểm tra và đi vào hoạt động")))}</b><br><span class="lrn-sub2">${
                            esc(tx(B("Last step", "Bước cuối")))}</span></span></div>
                    </nav>
                    <div class="lrn-zbpmain">
                        <div class="lrn-zeyebrow">${esc(tx(open.g.label))}</div>
                        <h3 class="lrn-zsetq">${esc(tx(f.question))}</h3>
                        <p class="lrn-note">${esc(tx(f.lead))}</p>
                        <div class="lrn-strip">
                            <button class="lrn-btn sm pri" ${navAttr(open.c.screen)}>${esc(openCard)}</button>
                            <button class="lrn-btn sm" data-coach="rep-set-right">${ic("check")}${
                                esc(tx(B("This is right", "Đã đúng")))}</button>
                        </div>
                        <p class="lrn-note">${esc(tx(B("Opens its full screen. Back brings you here.",
                            "Mở màn hình đầy đủ. Nút Quay lại đưa bạn về đây.")))}</p>
                        <div class="lrn-zhead lrn-zfoot">
                            <button class="lrn-btn sm ghost">${esc(tx(B("Back", "Quay lại")))}</button>
                            <span class="lrn-push"></span>
                            <button class="lrn-btn sm pri">${esc(tx(B("Next:", "Tiếp:")))}${SP}${esc(tx(next.c.label))}${ic("arrow-right")}</button>
                        </div>
                    </div>
                    <aside class="lrn-zpay lrn-zsetside">
                        <div class="lrn-panel" data-coach="rep-set-check">
                            <div class="lrn-zeyebrow">${esc(tx(B("Finish", "Hoàn tất")))}${DOT}${esc(tx(B("Check and go live", "Kiểm tra và đi vào hoạt động")))}</div>
                            <div class="lrn-zsetmeter">${setRing(done, needed.length)}<span><b>Hoa Sen Retail Co.</b><br><span class="lrn-sub2">${
                                esc(setNeededWords(done, needed.length))}</span></span></div>
                            ${sideRows}
                            <div class="lrn-zsetcheck ok">${ic("check-circle")}<span>${esc(N(rest))}${SP}${
                                esc(tx(B("more ready with defaults", "mục khác đã sẵn sàng với mặc định")))}</span></div>
                            <p class="lrn-note">${esc(tx(B("Still needed:", "Vẫn cần:")))}${SP}${esc(missing)}.</p>
                            <button class="lrn-btn sm pri" disabled="disabled">${esc(tx(B("Go live", "Đi vào hoạt động")))}</button>
                        </div>
                        <div class="lrn-panel lrn-zsetlive" data-coach="rep-set-live">
                            <div class="lrn-zeyebrow">${esc(tx(B("After Go live", "Sau khi đi vào hoạt động")))}</div>
                            <span class="lrn-zsetok">${ic("check")}</span>
                            <b>Hoa Sen Retail Co.${SP}${esc(tx(B("is live", "đã đi vào hoạt động")))}</b>
                            <span class="lrn-sub2">${esc(tx(B("Each area's own settings are next, whenever you are ready.",
                                "Tiếp theo là cài đặt riêng của từng mảng, khi bạn sẵn sàng.")))}</span>
                            <div class="lrn-strip">
                                <button class="lrn-btn sm">${esc(tx(B("See every setting", "Xem mọi cài đặt")))}</button>
                                <button class="lrn-btn sm pri">${esc(tx(B("Go to Home", "Về Trang chủ")))}</button>
                            </div>
                        </div>
                    </aside>
                </div>
            </div>`;
    },

    /* -------------------------------------------------- Salary Structures
       LEARN REFRESH step 5: as structures.xml draws it today — New structure,
       the quiet numbers line, the shared filter panel (FILTER wave 5), rows
       with rules and employees, and the list link. */
    structures() {
        const k = PRACTICE.structures.kpis;
        const rows = PRACTICE.structures.rows.map((s) => {
            const meta = s.code + DOT + s.country + DOT + tx(s.schedule);
            const counts = N(s.rules) + SP + tx(B("rules", "quy tắc")) + DOT
                + N(s.employees) + SP + T("employees");
            return `
            <div class="lrn-row">
                <span class="lrn-avatar">${ic("layers")}</span>
                <span><span class="lrn-nm">${esc(s.name)}${s.base ? `${SP}<span class="lrn-chip">${esc(tx(B("base", "căn cứ")))}</span>` : ""}</span><br>
                    <span class="lrn-sub2">${esc(meta)}</span><br>
                    <span class="lrn-sub2">${esc(counts)}</span></span>
                <span class="lrn-rr"><span class="lrn-chip">${esc(tx(s.badge))}</span>
                    <span class="lrn-sub2">${esc(tx(B("updated", "đã cập nhật")))}${SP}${esc(s.updated)}</span></span>
            </div>`;
        }).join("");
        /* LEARN REFRESH 2: Active / Draft / Deprecated joined the numbers line
           and filter the list; the status buttons are gone (446560e70). */
        const nums = [[B("Structures", "Cấu trúc"), k.structures], [B("Active", "Đang hoạt động"), k.active],
                      [B("Draft", "Nháp"), k.draft], [B("Deprecated", "Ngừng sử dụng"), k.deprecated],
                      [B("Salary rules", "Quy tắc lương"), k.rules],
                      [B("Employees covered", "Nhân viên áp dụng"), k.employees]];
        return `
            <div class="lrn-zhead"><span class="lrn-push"></span>
                <button class="lrn-btn sm pri" data-coach="sr-new">${ic("plus")}${
                    esc(tx(B("New structure", "Cấu trúc mới")))}</button></div>
            <div data-coach="sr-kpis">${quietNums(nums, "")}</div>
            <!-- FILTER wave 5 (2026-10-31): the shared filter panel. View
                 tabs, the Filters button that opens the left panel (Status,
                 Payroll country, Pay schedule), and the search. The numbers
                 above still filter. -->
            <div class="lrn-strip" data-coach="sr-filters">
                <span class="lrn-chip b">${esc(tx(B("All structures", "Tất cả cấu trúc")))}</span>
                <span class="lrn-chip">${esc(tx(B("Active", "Đang hoạt động")))}</span>
                <span class="lrn-chip">${esc(tx(B("Drafts", "Bản nháp")))}</span>
                <span class="lrn-chip">${ic("sliders")}${esc(tx(B("Filters", "Bộ lọc")))}</span>
                <span class="lrn-chip">${ic("search")}${esc(tx(B("Search a name or a code…", "Tìm tên hoặc mã…")))}</span>
            </div>
            <div class="lrn-panel">
                <div class="lrn-rows" data-coach="sr-roster">${rows}</div>
                <div class="lrn-foot2">
                    <button class="lrn-link" data-coach="sr-openall">${esc(tx(B("Open full structures list →", "Mở danh sách cấu trúc đầy đủ →")))}</button>
                </div>
            </div>`;
    },

    /* ---------------------------------------------------------- Statutory
       `rep-slipline` on the right exists ONLY here, and that is deliberate: the
       product's statutory cockpit shows RATES and a payslip shows ĐỒNG, and no
       single product screen shows both at once. L6's trace needs both ends in
       one DOM — spotlight.js draws nothing when either anchor is absent — so the
       far end is drawn here and registered as practice-only, which is what stops
       the Coach ever claiming to point at it on a live screen. Its rows are
       CASE, the same ones the payslips replica draws. */
    statutory() {
        const s = PRACTICE.statutory;
        const rates = POLICY.rows.map((r) => {
            const cap = tx(B("Ceiling", "Trần đóng")) + SP + M(r.ceiling);
            return `
            <div class="lrn-row">
                <span><span class="lrn-nm">${esc(tx(r.label))}</span><br>
                    <span class="lrn-sub2">${esc(cap)}</span></span>
                <span class="lrn-rr"><span class="lrn-chip b">${P(r.employee)}</span>
                    <span class="lrn-chip">${P(r.employer)}</span></span>
            </div>`;
        }).join("");
        const totals = P(POLICY.totalEmployee) + SLASH + P(POLICY.totalEmployer);

        const slabs = TAX.slabs.map((b) => {
            const band = b.to
                ? M(b.from) + DASH + M(b.to)
                : tx(B("above", "trên")) + SP + M(b.from);
            return `<div class="lrn-cr"><span>${esc(band)}</span><b>${P(b.rate)}</b></div>`;
        }).join("");
        const relief = tx(B("Personal relief", "Giảm trừ bản thân")) + SP
            + M(TAX.personalDeduction) + DOT
            + tx(B("per dependant", "mỗi người phụ thuộc")) + SP + M(TAX.dependentDeduction);

        const roster = PRACTICE.policies.map((p) => {
            const dates = tx(B("Effective", "Hiệu lực")) + SP + p.effective
                + (p.end ? ARROW + p.end : "");
            const legs = P(p.employee) + SLASH + P(p.employer);
            return `
            <div class="lrn-row">
                <span class="lrn-avatar">${ic("shield-check")}</span>
                <span><span class="lrn-nm">${esc(tx(p.name))}
                        <span class="lrn-faint">${esc(p.code)}</span></span><br>
                    <span class="lrn-sub2">${esc(dates)}</span></span>
                <span class="lrn-rr"><span class="lrn-chip ${p.active ? "ok" : ""}"
                    >${esc(tx(p.active ? B("Active", "Đang hiệu lực")
                                       : B("Archived", "Đã lưu trữ")))}</span>
                    <span class="lrn-sub2">${esc(legs)}</span></span>
            </div>`;
        }).join("");

        /* The worked example's statutory lines only — the far end of the trace. */
        const slip = CASE.slip.filter((t) => t.neg).map((t) => `
            <div class="lrn-cr"><span>${esc(tx(t.k))}</span>
                <b>−${esc(M(t.v))}</b></div>`).join("");
        const slipFor = CASE.emp.mai.name + DOT + tx(RUN.period) + DOT
            + tx(B("registered base", "mức đóng đã đăng ký")) + SP + M(CASE.emp.mai.base);
        const effective = tx(B("Effective from", "Có hiệu lực từ")) + SP + POLICY.effective;

        return `
            <div class="lrn-grid g6" data-coach="st-kpis">
                ${kpiTile("receipt", "", M(s.contributions), B("Contributions", "Tổng đóng bảo hiểm"))}
                ${kpiTile("users", "", M(s.employeeLeg), B("Employee leg", "Phần người lao động"))}
                ${kpiTile("bar-chart", "", M(s.employerLeg), B("Employer leg", "Phần doanh nghiệp"))}
                ${kpiTile("shield-check", "pos", N(PRACTICE.policies.length), B("Policies", "Chính sách"))}
                ${kpiTile("pie", "", N(s.taxTables), B("Tax tables", "Biểu thuế"))}
                ${kpiTile("user-plus", "", N(s.dependents), B("Dependents", "Người phụ thuộc"))}
            </div>
            <div class="lrn-strip">
                <button class="lrn-btn pri" data-coach="st-new">${ic("plus")}${
                    esc(tx(B("Insurance policy", "Chính sách bảo hiểm")))}</button>
            </div>
            <div class="lrn-grid g2 top">
                <div class="lrn-panel" data-coach="st-rates">
                    <h3>${ic("shield-check")}${esc(tx(B(
                        "Active insurance rates", "Tỷ lệ bảo hiểm đang hiệu lực")))}</h3>
                    <div class="lrn-strip" data-coach="st-effective">
                        <span class="lrn-chip">${ic("clock")}${esc(effective)}</span>
                        <span class="lrn-chip">${esc(POLICY.code)}</span>
                    </div>
                    <div class="lrn-kv2">
                        <span>${esc(tx(B("Scheme", "Loại bảo hiểm")))}</span>
                        <b>${esc(tx(B("Employee / Employer",
                                      "Người lao động / Doanh nghiệp")))}</b>
                    </div>
                    <div class="lrn-rows">${rates}</div>
                    <div class="lrn-kv2">
                        <span>${esc(tx(B("Total", "Tổng cộng")))}</span><b>${esc(totals)}</b>
                    </div>
                </div>
                <div class="lrn-panel" data-coach="rep-slipline">
                    <h3>${ic("receipt")}${esc(tx(B(
                        "What those rates deduct", "Các tỷ lệ đó khấu trừ bao nhiêu")))}</h3>
                    <p class="lrn-note">${esc(slipFor)}</p>
                    <div class="lrn-calc">${slip}</div>
                </div>
            </div>
            <div class="lrn-panel" data-coach="st-slabs">
                <h3>${ic("pie")}${esc(tx(B(
                    "Tax brackets (progressive)", "Biểu thuế TNCN (luỹ tiến)")))}</h3>
                <div class="lrn-calc">${slabs}</div>
                <p class="lrn-note">${esc(relief)}</p>
            </div>
            <div class="lrn-tabs" data-coach="st-filters">
                ${[B("Insurance policies", "Chính sách bảo hiểm"), B("Tax tables", "Biểu thuế"),
                   B("Active only", "Chỉ đang hiệu lực")].map(
                    (f, i) => `<button aria-selected="${i === 0}">${esc(tx(f))}</button>`).join("")}
            </div>
            <div class="lrn-panel">
                <h3>${ic("clock")}${esc(tx(B("Policy history", "Lịch sử chính sách")))}</h3>
                <div class="lrn-rows" data-coach="st-roster">${roster}</div>
                <p class="lrn-note">${esc(tx(B(
                    "A rate change is a new record with its own code and effective date, and the outgoing one is end-dated. The policy in force is the active one with the latest effective date.",
                    "Đổi tỷ lệ là tạo bản ghi mới với mã và ngày hiệu lực riêng, còn bản cũ được đặt ngày kết thúc. Chính sách đang hiệu lực là bản còn bật có ngày hiệu lực mới nhất.")))}</p>
            </div>`;
    },

    /* ------------------------------------------------------- Integrations
       LEARN REFRESH step 5: integrations.xml as it is today (Connect a
       system, the numbers line with Feeds · N stale, Connectors / Data, the
       roster with "N mappings" as a door into Mapping), the connector's own
       screen with its Automatic fetch panel, and Arrivals from the connected
       system. */
    integrations() {
        const k = PRACTICE.integrationKpis;
        const cs = PRACTICE.connectorScreen;
        const rows = PRACTICE.connectors.map((c) => {
            const meta = tx(c.type) + DOT + tx(c.last);
            const counts = N(c.feeds) + SP + tx(B("feeds", "nguồn cấp")) + DOT + N(c.staged) + SP
                + tx(B("staged", "đang chờ")) + DOT + N(c.synced) + SP + tx(B("synced", "đã đồng bộ"));
            return `
            <div class="lrn-row ${c.status === "err" ? "hit" : ""}">
                <span class="lrn-avatar">${ic(c.icon)}</span>
                <span><span class="lrn-nm">${esc(tx(c.name))}</span><br>
                    <span class="lrn-sub2">${esc(meta)}</span><br>
                    <span class="lrn-sub2">${esc(counts)}</span></span>
                <span class="lrn-rr"><button class="lrn-link">${N(c.mappings)}${SP}${esc(tx(B("mappings", "ánh xạ")))}</button>
                    <span class="lrn-chip ${c.status === "err" ? "danger" : "ok"}">${
                        esc(tx(c.status === "err" ? B("Error", "Lỗi") : B("Connected", "Đã kết nối")))}</span></span>
            </div>`;
        }).join("");
        const nums = [[B("Connectors", "Bộ kết nối"), k.connectors], [B("Connected", "Đã kết nối"), k.connected],
                      [B("Errors", "Lỗi"), k.errors], [B("Synced records", "Bản ghi được đồng bộ"), k.synced],
                      [B("Field mappings", "Ánh xạ trường"), k.mappings], [B("Staged records", "Bản ghi đang chờ"), k.staged]];
        const feeds = `<span class="lrn-yw"><b>${N(k.feeds)}</b>${SP}${esc(tx(B("Feeds", "Nguồn cấp dữ liệu")))}${DOT}${N(k.stale)}${SP}${esc(tx(B("stale", "cũ")))}</span>`;
        const arrivals = PRACTICE.arrivals.map((a) => `<div class="lrn-kv2"><span>${esc(a.when)}${DOT}<b>${esc(a.who)}</b>${DOT}${
            esc(tx(a.what))}</span><span class="lrn-chip ${a.outcome.en === "review" ? "warn" : "ok"}">${esc(tx(a.outcome))}</span></div>`).join("");
        return `
            <div class="lrn-zhead"><span class="lrn-push"></span>
                <button class="lrn-btn sm pri" data-coach="ig-connect">${ic("plug")}${
                    esc(tx(B("Connect a system", "Kết nối một hệ thống")))}</button></div>
            <div data-coach="ig-kpis">${quietNums(nums, "")}<div class="lrn-ynums">${feeds}</div></div>
            <!-- FILTER W6 (2026-10-31): the shared filter panel over the
                 connectors — view tabs, a Filters button (Connection, System,
                 Last synced…), the search. -->
            <div class="lrn-tabs" data-coach="ig-filters">
                ${[B("All connectors", "Tất cả bộ kết nối"), B("Needs attention", "Cần xử lý"), B("Never synced", "Chưa đồng bộ lần nào"),
                   B("Synced today", "Đồng bộ hôm nay")].map(
                    (f, i) => `<button aria-selected="${i === 0}">${esc(tx(f))}</button>`).join("")}
                <span class="lrn-chip">${ic("sliders")}${esc(tx(B("Filters", "Bộ lọc")))}</span>
                <span class="lrn-chip">${ic("search")}${esc(tx(B("Search connectors…", "Tìm bộ kết nối…")))}</span>
            </div>
            <div class="lrn-ywf">
                <div class="lrn-ywfmain">
                    <div class="lrn-rows" data-coach="ig-roster">${rows}</div>
                    <div class="lrn-panel" data-coach="rep-ig-arrivals">
                        <h3>${ic("inbox")}${esc(tx(EN("Arrivals from the connected system")))}</h3>${arrivals}
                        <p class="lrn-note">${esc(tx(B("Found by typing \"Arrivals\" in the search bar.",
                            "Tìm bằng cách gõ \"Arrivals\" vào thanh tìm kiếm.")))}</p>
                    </div>
                </div>
                <aside class="lrn-panel lrn-ydock">
                    <h3>${ic("database")}${esc(cs.name)}</h3>
                    <div class="lrn-strip" data-coach="ic-actions">${cs.actions.map((a, i) =>
                        `<button class="lrn-btn sm ${i === 1 ? "pri" : "ghost"}">${esc(tx(a))}</button>`).join("")}</div>
                    <div class="lrn-strip">${cs.more.map((a) => `<button class="lrn-btn sm ghost">${esc(tx(a))}</button>`).join("")}</div>
                    <div class="lrn-panel" data-coach="ic-fetch">
                        <b>${ic("clock")}${esc(tx(B("Automatic fetch", "Tự động lấy dữ liệu")))}</b>
                        <label class="lrn-sub2">${ic("check")}${esc(tx(B("Fetch this system's data automatically", "Tự động lấy dữ liệu từ hệ thống này")))}</label>
                        <div class="lrn-kv2"><span>${esc(tx(B("How often", "Tần suất")))}</span><b>${esc(tx(cs.schedule.every))}${DOT}${esc(tx(B("On day", "Vào ngày")))}${SP}${cs.schedule.day}${DOT}${esc(cs.schedule.at)}</b></div>
                        <div class="lrn-kv2"><span>${esc(tx(B("Next run", "Lần chạy tiếp theo")))}</span><b>${esc(cs.schedule.next)}</b></div>
                        <span class="lrn-sub2">${esc(tx(cs.schedule.last))}</span>
                    </div>
                </aside>
            </div>`;
    },

    /* ------------------------------------------- the three shared ledgers
       ONE renderer, three screens — mirroring pb_payrun_ledgers, which really
       does serve all three from one template. Giving each its own renderer here
       would teach three screens that the product treats as one. */
    fullfinal() {
        return ledgerHTML("fullfinal");
    },

    proration() {
        return ledgerHTML("proration");
    },

    retro() {
        return ledgerHTML("retro");
    },

    /* ==================================================================
       LEARN REFRESH step 3 — PAYROLL SETUP.
       Nine views over six stations. Anchors that exist in the product carry
       the product's own names (bp-*, mp-*, ct-*, am-*, rd-*, gp-*, ex-money);
       what exists only here is rep-* and registered as practice.
       ================================================================== */

    /* ---------------- Settings › Guided setup › New configuration · Start */
    blueprint() {
        const b = PRACTICE.blueprint;
        const tiles = (list) => list.map((t) => `
            <span class="lrn-ztile ${t.on ? "on" : ""}">${t.on ? ic("check") : ""}<b>${esc(tx(t.name))}</b></span>`).join("");
        const starters = b.starters.map((s) => {
            const badge = s.badge ? `<span class="lrn-chip ok">${esc(tx(B("Certified", "Được chứng nhận")))}</span>` : "";
            return `<span class="lrn-ztile ${s.on ? "on" : ""}">${s.on ? ic("check") : ic("layers")}<b>${
                esc(tx(s.name))}</b>${badge}</span>`;
        }).join("");
        return `
            ${bpTop(b)}
            <div class="lrn-zbp">
                ${bpRail(0)}
                <div class="lrn-zbpmain">
                    <div class="lrn-zeyebrow">${esc(tx(B("01 / Choose your starting point", "01 / Chọn điểm bắt đầu")))}</div>
                    <div class="lrn-panel" data-coach="bp-identity">
                        <h3>${ic("user-check")}${esc(tx(B("Identity", "Định danh")))}</h3>
                        <div class="lrn-kv2"><span>${esc(tx(B("Company", "Công ty")))}</span><b>Hoa Sen Retail Co.</b></div>
                        <div class="lrn-kv2"><span>${esc(tx(B("Configuration name", "Tên cấu hình")))}</span><b>${esc(b.name)}</b></div>
                        <div class="lrn-kv2" data-coach="bp-country"><span>${esc(tx(B("Country", "Quốc gia")))}</span>
                            <b>${esc(tx(b.country))}${SP}<span class="lrn-chip b">${ic("banknote")}${esc(tx(b.money))}</span></b></div>
                        <div class="lrn-kv2"><span>${esc(tx(B("Pay cycle", "Chu kỳ thanh toán")))}</span><b>${esc(tx(b.cycle))}</b></div>
                        <div class="lrn-kv2"><span>${esc(tx(B("Effective from", "Có hiệu lực từ")))}</span><b>${esc(b.effective)}</b></div>
                    </div>
                    <div class="lrn-panel" data-coach="bp-starters">
                        <h3>${ic("layers")}${esc(tx(B("How would you like to start?", "Bạn muốn bắt đầu như thế nào?")))}</h3>
                        <div class="lrn-ztiles">${starters}</div>
                    </div>
                    <div class="lrn-grid g2 top">
                        <div class="lrn-panel" data-coach="bp-audience">
                            <h3>${ic("users")}${esc(tx(B("Who are you paying?", "Bạn đang trả lương cho ai?")))}</h3>
                            <div class="lrn-ztiles">${tiles(b.audiences)}</div>
                        </div>
                        <div class="lrn-panel" data-coach="bp-reallife">
                            <h3>${ic("calendar")}${esc(tx(B("Real life belongs in the design", "Đời thực phải có trong thiết kế")))}</h3>
                            <div class="lrn-ztiles">${tiles(b.reallife)}</div>
                        </div>
                    </div>
                    ${bpFoot(1, B("Continue to pay rules", "Tiếp tục sang Quy tắc lương"), 0)}
                </div>
                ${bpPay(b, false)}
            </div>`;
    },

    /* ------------------------- New configuration · Pay rules (sub-screen) */
    blueprint_rules() {
        const b = PRACTICE.blueprint;
        const rows = b.rules.map((r) => `
            <div class="lrn-zrule ${r.added ? "added" : ""}" ${r.added ? ATTR_BP_ADDED : ""}>
                <span class="lrn-chip ${r.added ? "ok" : ""}">${esc(r.code)}</span>
                <span class="lrn-zsay">${esc(tx(r.say))}</span>
                <code>${esc(r.f)}</code>
            </div>`).join("");
        const tabs = [B("Components", "Thành phần"), B("Tax & protection", "Thuế & bảo hiểm"),
                      B("Calendar & payment", "Lịch & chi trả")].map((t, i) =>
            `<button aria-selected="${i === 0}">${esc(tx(t))}</button>`).join("");
        return `
            ${bpTop(b)}
            <div class="lrn-zbp">
                ${bpRail(1)}
                <div class="lrn-zbpmain">
                    <div class="lrn-zeyebrow">${esc(tx(B("02 / What goes into pay", "02 / Những gì tạo nên tiền lương")))}</div>
                    <div class="lrn-tabs">${tabs}</div>
                    <div class="lrn-panel" data-coach="rep-bp-rules">
                        <h3>${ic("list-checks")}${esc(tx(B("Every component. One clear rule.", "Mỗi thành phần. Một quy tắc rõ ràng.")))}</h3>
                        ${rows}
                    </div>
                    ${bpFoot(2, B("Continue to Tax & protection", "Tiếp tục sang Thuế & bảo hiểm"), b.rules.length)}
                </div>
                ${bpPay(b, true)}
            </div>`;
    },

    /* ---------------------- Settings › Integrations › Mapping · Journey */
    mapping() {
        const m = PRACTICE.mapping;
        const h = m.header;
        const headline = N(h.inputs) + SP + tx(B("needs a source", "cần một nguồn")) + DOT
            + N(h.fed) + SP + tx(B("fed", "đã có nguồn")) + DOT
            + N(h.unfed) + SP + tx(B("not fed yet", "chưa có nguồn"));
        const sys = m.systems.map((s) => `
            <div class="lrn-zcard">
                <b>${esc(s.name)}</b><span class="lrn-sub2">${esc(tx(s.sub))}</span>
                ${s.rows.map((r, i) => `<span class="lrn-zfield" ${s.id === "sys" && i === 0 ? ATTR_JNY_FILE : ""}>${
                    esc(typeof r === "string" ? r : tx(r))}</span>`).join("")}
            </div>`).join("");
        const feeds = m.feeds.map((f) => `
            <div class="lrn-zcard"><b>${esc(tx(f.name))}</b>
                ${f.rows.map((r, i) => `<span class="lrn-zfield" ${i === 0 ? ATTR_JNY_FEED : ""}>${esc(r)}</span>`).join("")}
            </div>`).join("");
        const xf = m.transforms.map((x) => `
            <div class="lrn-zcard" data-coach="rep-jny-xform"><b>${ic("sigma")}${esc(tx(x.name))}</b>
                <span class="lrn-sub2">${esc(tx(x.sub))}</span></div>`).join("");
        const scheme = m.scheme.map((r) => `
            <span class="lrn-zfield ${r.fed ? "" : "unfed"}" ${r.code === "LCB" ? ATTR_JNY_SCHEME : ""}>${
                esc(r.code)}${DOT}${esc(tx(r.label))}${r.fed ? "" : DOT + esc(tx(B("not fed", "chưa có nguồn")))}</span>`).join("");
        const src = m.source.map((g) => `<span class="lrn-zfield">${esc(tx(g))}</span>`).join("");
        const lane = (icon, label, body) => `
            <div class="lrn-zlane"><div class="lrn-zlaneh">${ic(icon)}<span>${esc(tx(label))}</span></div>${body}</div>`;
        return `
            ${mapTop(m, headline)}
            <div class="lrn-panel lrn-zjny">
                <div class="lrn-zjbar" data-coach="mp-jbar"><b>${esc(m.to)}</b><span class="lrn-sub2">${esc(headline)}</span>
                    <span class="lrn-zq">${ic("search")}${esc(tx(B("Filter the journey…", "Lọc hành trình…")))}</span></div>
                <div class="lrn-zlanes" data-coach="mp-lanes">
                    ${lane("database", B("Files & systems", "Tệp & hệ thống"), sys)}
                    ${lane("database", B("Feeds", "Nguồn cấp dữ liệu"), feeds)}
                    ${lane("sigma", B("Transformations", "Chuyển đổi"), xf)}
                    ${lane("calculator", B("Scheme", "Chương trình lương"), `<div class="lrn-zcard"><b>${esc(RUN.config)}</b>${scheme}</div>`)}
                    ${lane("users", B("Payobook Source", "Nguồn Payobook"), `<div class="lrn-zcard" data-coach="rep-jny-source"><b>${
                        esc(tx(B("Payobook Source", "Nguồn Payobook")))}</b>${src}<span class="lrn-zact">${ic("arrow-right")}${
                        esc(tx(B("Open Records Desk", "Mở Records Desk")))}</span></div>`)}
                </div>
            </div>
            <div class="lrn-panel lrn-zslip" data-coach="rep-jny-slip">
                <h3>${ic("receipt")}${esc(CASE.emp.mai.name)}${DOT}${esc(tx(RUN.period))}</h3>
                <div class="lrn-cr"><span>${esc(tx(CASE.slip[0].k))}</span><b>${esc(M(CASE.slip[0].v))}</b></div>
                <p class="lrn-note">${esc(tx(B(
                    "Her payslip line — the far end of the wire. Drawn here so the whole road fits on one screen.",
                    "Dòng trên phiếu lương của cô ấy — điểm cuối của sợi dây. Vẽ ở đây để cả chặng đường nằm trên một màn hình.")))}</p>
            </div>`;
    },

    /* ------------------------- Mapping · Spreadsheet columns → Scheme */
    mapping_sheet() {
        const m = PRACTICE.mapping;
        const cols = m.sheetColumns.map((c) => `
            <div class="lrn-row ${c.clash ? "hit" : ""}">
                <span class="lrn-avatar">${ic("table")}</span>
                <span><span class="lrn-nm">${esc(tx(c.col))}</span><br>
                    <span class="lrn-sub2">${esc(tx(B("e.g.", "ví dụ")))}${SP}${esc(c.eg)}</span></span>
                <span class="lrn-rr">${ic("arrow-right")}<span class="lrn-chip b">${esc(c.to)}</span></span>
            </div>`).join("");
        const runv = m.runValues.map((r) => `<div class="lrn-kv2"><span>${esc(tx(r.k))}</span><b>${esc(r.v)}</b></div>`).join("");
        const lane = tx(B("From this pay run", "Từ đợt lương này")) + DOT + tx(RUN.period);
        return `
            ${mapTop(m, "")}
            <div class="lrn-panel lrn-zdrop" data-coach="mp-ramp">
                <h3>${ic("table")}${esc(tx(B("Drop this period's spreadsheet here to see its columns",
                                            "Thả bảng tính của kỳ này vào đây để xem các cột")))}</h3>
                <p class="lrn-note">${esc(tx(B(
                    "It reads the headings and one example row. It imports no numbers.",
                    "Nó chỉ đọc tiêu đề và một dòng ví dụ. Nó không nhập con số nào.")))}</p>
                <div class="lrn-strip"><button class="lrn-btn sm">${ic("download")}${
                    esc(tx(B("Download a template built from this scheme", "Tải mẫu dựng từ chương trình lương này")))}</button></div>
            </div>
            <div class="lrn-grid g2 top">
                <div class="lrn-panel">
                    <h3>${ic("git-merge")}${esc(tx(B("Columns wired to the scheme", "Các cột đã nối vào chương trình lương")))}</h3>
                    ${cols}
                </div>
                <div class="lrn-panel" data-coach="rep-mp-runlane">
                    <h3>${ic("calendar")}${esc(lane)}</h3>
                    ${runv}
                    <p class="lrn-note">${esc(tx(B(
                        "Values the pay run itself knows. Wire one to a component and nobody has to type it into the file.",
                        "Những giá trị chính đợt lương đã biết. Nối một giá trị vào thành phần là không ai phải gõ nó vào tệp.")))}</p>
                </div>
            </div>
            <div class="lrn-panel lrn-zdialog" data-coach="rep-mp-conflict">
                <h3>${ic("alert-triangle")}${esc(tx(B("“PC” will read more than one source", "“PC” sẽ đọc nhiều hơn một nguồn")))}</h3>
                <p class="lrn-note">${esc(tx(B(
                    "The HR system already feeds Allowances. Keep both and the system is read first; the spreadsheet only fills the box when the system sent nothing.",
                    "Hệ thống nhân sự đã cấp Phụ cấp. Giữ cả hai thì hệ thống được đọc trước; bảng tính chỉ điền vào ô khi hệ thống không gửi gì.")))}</p>
                <div class="lrn-strip">
                    <button class="lrn-btn sm pri">${esc(tx(B("Add source", "Thêm nguồn")))}</button>
                    <button class="lrn-btn sm">${esc(tx(B("Use the spreadsheet instead", "Thay vào đó hãy sử dụng bảng tính")))}</button>
                    <button class="lrn-btn sm ghost">${esc(tx(B("Cancel", "Huỷ")))}</button>
                </div>
            </div>`;
    },

    /* -------------------------------- Mapping · Component treatment */
    treatment() {
        const t = PRACTICE.treatment;
        const c = t.counts;
        const rows = t.rows.map((r) => `
            <tr class="${r.clash ? "clash" : ""}${SP}${r.review ? "review" : ""}">
                <td><b>${esc(tx(r.name))}</b><br><span class="lrn-faint">${esc(r.code)}</span></td>
                <td><span class="lrn-chip">${esc(tx(r.from))}</span></td>
                <td>${esc(tx(r.group))}</td>
                <td>${r.role ? esc(tx(t.roles[r.role])) : `<span class="lrn-chip warn">${esc(tx(B("needs your answer", "cần câu trả lời của bạn")))}</span>`}</td>
                <td class="c">${r.sub ? ic("check") : ""}</td>
                <td>${r.signal ? esc(tx(t.signals[r.signal])) : `<span class="lrn-faint">—</span>`}</td>
                <td>${esc(tx(t.types[r.type]))}</td>
            </tr>`).join("");
        return `
            ${mapTop(PRACTICE.mapping, "")}
            <div class="lrn-panel">
                <div class="lrn-zhead" data-coach="tr-head">
                    <h3>${ic("settings")}${esc(tx(B("How each component is treated", "Cách xử lý từng thành phần")))}</h3>
                    <span class="lrn-push"></span>
                    <button class="lrn-btn sm">${ic("rotate-ccw")}${esc(tx(B("Re-classify from the formulas", "Phân loại lại từ các công thức")))}</button>
                    <button class="lrn-btn sm pri" disabled="disabled" data-coach="tr-save">${esc(tx(B("Save", "Lưu")))}</button>
                </div>
                <div class="lrn-strip" data-coach="tr-filters">
                    <span class="lrn-chip b">${esc(tx(B("All", "Tất cả")))}${SP}${N(c.all)}</span>
                    <span class="lrn-chip warn">${esc(tx(B("Needs your answer", "Cần câu trả lời của bạn")))}${SP}${N(c.review)}</span>
                    <span class="lrn-chip warn">${esc(tx(B("Type says otherwise", "Loại giá trị nói khác")))}${SP}${N(c.clash)}</span>
                </div>
                <p class="lrn-callout warn" data-coach="rep-ct-warn">${ic("alert-triangle")}<span>${esc(tx(B(
                    "1 component is counted in hours, days or percent, yet is set to add to or come off net pay. Hours reach net pay by multiplying an amount, so it should be Information only.",
                    "1 thành phần được tính bằng giờ, ngày hoặc phần trăm, nhưng lại được đặt để cộng vào hoặc trừ khỏi thực nhận. Giờ đi vào thực nhận bằng cách nhân với một số tiền, nên nó phải là Chỉ để tham khảo.")))}</span></p>
                <div class="lrn-ztablewrap">
                <table class="lrn-ztable" data-coach="tr-table">
                    <thead><tr>
                        <th>${esc(tx(B("Component", "Thành phần")))}</th><th data-coach="tr-col-lane">${esc(tx(B("Comes from", "Đến từ")))}</th>
                        <th data-coach="tr-col-group">${esc(tx(B("Report group", "Nhóm báo cáo")))}</th><th data-coach="tr-col-role">${esc(tx(B("Pay role", "Vai trò trong lương")))}</th>
                        <th class="c" data-coach="tr-col-rollup">${esc(tx(B("Included in another total", "Đã tính trong một tổng khác")))}</th>
                        <th data-coach="tr-col-signal">${esc(tx(B("Run signal", "Tín hiệu cho đợt lương")))}</th><th data-coach="tr-col-kind">${esc(tx(B("Value type", "Loại giá trị")))}</th>
                    </tr></thead>
                    <tbody>${rows}</tbody>
                </table>
                </div>
            </div>`;
    },

    /* ------------------------------------------ Settings › Approvals */
    matrix() {
        const x = PRACTICE.matrix;
        const route = (labels) => labels.length
            ? labels.map((l) => esc(tx(l))).join(ARROW)
            : esc(tx(B("No approval needed", "Không cần phê duyệt")));
        const body = x.areas.map((a) => `
            <tr class="lrn-zarea"><td colspan="4">${esc(tx(a.name))}${SP}<span class="lrn-tabn">${N(a.rows.length)}</span></td></tr>
            ${a.rows.map((r) => `
            <tr ${r.pay ? ATTR_AM_PAYROW : ""}>
                <td><b>${esc(tx(r.name))}</b>${r.fast ? `<span class="lrn-chip b">${ic("zap")}${esc(tx(B("no approval needed", "không cần phê duyệt")))}</span>` : ""}
                    <br><span class="lrn-sub2">${route(r.route)}</span></td>
                <td>${esc(tx(r.applies))}</td>
                <td><span class="lrn-chip ${x.statuses[r.status].t}">${esc(tx(x.statuses[r.status].l))}</span></td>
                <td>${esc(r.v)}</td>
            </tr>`).join("")}`).join("");
        const tabs = [B("Matrix", "Ma trận"), B("People & backups", "Con người & người thay thế"), B("History", "Lịch sử")]
            .map((t, i) => `<button aria-selected="${i === 0}">${esc(tx(t))}</button>`).join("");
        return `
            <div class="lrn-zhero" data-coach="am-hero">
                <div><div class="lrn-zeyebrow">${ic("stamp")}${esc(tx(B("Settings", "Cài đặt")))}</div>
                    <h3>${esc(tx(B("Approval Matrix", "Ma trận phê duyệt")))}</h3>
                    <span class="lrn-sub2">${esc(tx(B("Every check, in one place. Decide who signs off what, for each part of the business, in plain words.",
                        "Mọi bước kiểm tra, ở một nơi. Quyết định ai phê duyệt việc gì, cho từng phần của doanh nghiệp, bằng lời lẽ dễ hiểu.")))}</span></div>
                <div class="lrn-strip">
                    <button class="lrn-btn sm ghost">${ic("upload")}${esc(tx(B("Bring in from a spreadsheet", "Nạp từ bảng tính")))}</button>
                    <button class="lrn-btn sm pri" ${navAttr("matrix_builder")}>${ic("plus")}${esc(tx(B("Create a workflow", "Tạo một luồng phê duyệt")))}</button>
                </div>
            </div>
            <div class="lrn-tabs" data-coach="am-tabs">${tabs}</div>
            <div class="lrn-strip" data-coach="am-filters">
                <span class="lrn-chip b">${esc(tx(B("All areas", "Mọi mảng")))}</span>
                <span class="lrn-chip">${esc(tx(B("Payroll", "Tiền lương")))}</span>
                <span class="lrn-chip">${esc(tx(B("People", "Nhân sự")))}</span>
                <span class="lrn-chip">${esc(tx(B("Any status", "Mọi trạng thái")))}</span>
            </div>
            <div class="lrn-panel">
                <div class="lrn-zhead" data-coach="am-bulk">
                    <b>${esc(tx(B("5 processes", "5 quy trình")))}</b><span class="lrn-push"></span>
                    <button class="lrn-btn sm">${ic("zap")}${esc(tx(B("No approval needed for all", "Không cần phê duyệt cho tất cả")))}</button>
                </div>
                <div class="lrn-ztablewrap">
                <table class="lrn-ztable" data-coach="am-table">
                    <thead><tr><th>${esc(tx(B("Process and the route it follows", "Quy trình và lộ trình nó đi theo")))}</th>
                        <th>${esc(tx(B("Applies to", "Áp dụng cho")))}</th><th>${esc(tx(B("Status", "Trạng thái")))}</th>
                        <th>${esc(tx(B("Version", "Phiên bản")))}</th></tr></thead>
                    <tbody>${body}</tbody>
                </table>
                </div>
                <p class="lrn-note" data-coach="am-foot">${esc(tx(B(
                    "A row is In use only when its route is published and the feature behind it is wired up. Any process may be set to No approval needed; the row says so out loud and every use is still recorded.",
                    "Một dòng chỉ Đang dùng khi lộ trình của nó đã được ban hành và tính năng đứng sau đã được nối. Quy trình nào cũng có thể đặt Không cần phê duyệt; dòng đó nói rõ điều này và mọi lần dùng vẫn được ghi lại.")))}</p>
            </div>`;
    },

    /* ------------------------------------ Approval Matrix · the builder */
    matrix_builder() {
        const bd = PRACTICE.matrix.builder;
        const prog = [B("Purpose", "Mục đích"), B("People", "Nhân sự"), B("Safeguards", "Bảo vệ"),
                      B("Review", "Xem lại"), B("Publish", "Ban hành")].map((p, i) => `
            <div class="lrn-wstep ${i < 4 ? "done" : "cur"}"><span class="lrn-wdot">${i < 4 ? ic("check") : i + 1}</span><span>${esc(tx(p))}</span></div>`).join("");
        const steps = bd.steps.map((s, i) => `
            <div class="lrn-zstep">
                <span class="lrn-zstepn">${i + 1}</span>
                <span><b>${esc(tx(s.title))}</b><br><span class="lrn-sub2">${esc(tx(s.kind))}${DOT}${esc(s.who)}</span>${
                    s.band ? `<br><span class="lrn-chip warn">${esc(tx(s.band))}</span>` : ""}</span>
            </div>`).join("");
        const kinds = bd.kinds.map((k) => `<span class="lrn-chip">${esc(tx(k))}</span>`).join("");
        const guards = bd.safeguards.map((g) => `<div class="lrn-kv2"><span>${esc(tx(g))}</span><b>${ic("check")}</b></div>`).join("");
        return `
            <div class="lrn-strip"><button class="lrn-link" ${navAttr("matrix")}>${ic("chevron-left")}${
                esc(tx(B("Approval Matrix", "Ma trận phê duyệt")))}</button><b>${esc(tx(B("Pay run", "Đợt lương")))}</b></div>
            <div class="lrn-rail" data-coach="rep-am-bsteps">${prog}</div>
            <div class="lrn-grid g2 top">
                <div class="lrn-panel" data-coach="rep-am-route">
                    <h3>${ic("git-branch")}${esc(tx(B("The route", "Lộ trình")))}</h3>
                    ${steps}
                    <h4>${esc(tx(B("Add a step", "Thêm một bước")))}</h4>
                    <div class="lrn-strip">${kinds}</div>
                </div>
                <div class="lrn-panel" data-coach="rep-am-guards">
                    <h3>${ic("shield-check")}${esc(tx(B("Safeguards", "Bảo vệ")))}</h3>
                    ${guards}
                    <button class="lrn-btn sm ghost">${ic("users")}${esc(tx(B("Try an example", "Thử một ví dụ")))}</button>
                </div>
            </div>
            <div class="lrn-panel" data-coach="rep-am-publish">
                <h3>${ic("stamp")}${esc(tx(B("Publish", "Ban hành")))}</h3>
                <div class="lrn-kv2"><span>${esc(tx(B("New requests follow it from", "Yêu cầu mới đi theo nó từ")))}</span><b>${esc(bd.from)}</b></div>
                <p class="lrn-note">${esc(tx(B(
                    "Requests already on their way finish on the route they started on. Publishing never moves them.",
                    "Những yêu cầu đang trên đường sẽ đi hết lộ trình mà chúng đã bắt đầu. Ban hành không bao giờ chuyển chúng sang lộ trình mới.")))}</p>
                <button class="lrn-btn pri">${ic("stamp")}${esc(tx(B("Publish this route", "Ban hành lộ trình này")))}</button>
            </div>`;
    },

    /* ----------------------------------------------- People › Records */
    records() {
        const r = PRACTICE.records;
        const head = r.picked.map((p) => `<th>${esc(tx(p))}</th>`).join("");
        const rows = r.rows.map((row) => `
            <tr><td><b>${esc(row.emp.name)}</b><br><span class="lrn-faint">${esc(row.emp.code)}</span></td>
                ${row.vals.map((v, i) => {
                    const edited = (row.edit || []).includes(i);
                    const shown = typeof v === "number" ? M(v) : v;
                    return `<td class="${edited ? "edited" : ""}">${esc(shown)}</td>`;
                }).join("")}</tr>`).join("");
        const changes = r.rows.filter((row) => row.edit).map((row) => {
            const i = row.edit[0];
            const was = typeof row.was[0] === "number" ? M(row.was[0]) : row.was[0];
            const now = typeof row.vals[i] === "number" ? M(row.vals[i]) : row.vals[i];
            return `<div class="lrn-kv2"><span>${esc(row.emp.name)}${DOT}${esc(tx(r.picked[i]))}</span><b>${esc(was)}${ARROW}${esc(now)}</b></div>`;
        }).join("");
        const reviewLabel = tx(B("Review", "Xem lại")) + SP + N(r.changes) + SP + tx(B("changes", "thay đổi"));
        const fieldsLabel = RUN.scheme + DOT + N(r.fields) + SP + tx(B("fields", "trường"));
        return `
            <div class="lrn-zhead" data-coach="rd-head">
                <span class="lrn-sub2">${esc(tx(B("Update the employee, contract and bank details your pay scheme reads — one person or hundreds at once.",
                    "Cập nhật thông tin nhân viên, hợp đồng và ngân hàng mà chương trình lương của bạn đọc — một người hay hàng trăm người cùng lúc.")))}</span>
                <span class="lrn-push"></span>
                <span class="lrn-chip b" data-coach="rd-scheme">${ic("layers")}${esc(fieldsLabel)}</span>
                <span class="lrn-strip lrn-zinline" data-coach="rd-file">
                    <button class="lrn-btn sm ghost">${ic("download")}${esc(tx(B("Export with data", "Xuất kèm dữ liệu")))}</button>
                    <button class="lrn-btn sm ghost">${ic("upload")}${esc(tx(B("Import a file", "Nhập một tệp")))}</button>
                </span>
                <button class="lrn-btn sm ghost" data-coach="rd-history">${ic("clock")}${esc(tx(B("History", "Lịch sử")))}</button>
                <button class="lrn-btn sm pri" data-coach="rd-review">${ic("check-circle")}${esc(reviewLabel)}</button>
            </div>
            <div class="lrn-zdesk">
                <!-- FILTER W6 (2026-10-31): WHO is the shared filter panel —
                     view tabs, the Filters button (the Employees list's own
                     sections plus the pay feed's employment status), the
                     search, and the applied filters as chips. -->
                <div class="lrn-panel" data-coach="rd-who">
                    <div class="lrn-strip">
                        <span class="lrn-chip b">${esc(tx(B("All people", "Tất cả mọi người")))}</span>
                        <span class="lrn-chip">${esc(tx(B("Running contracts", "Hợp đồng đang chạy")))}</span>
                        <span class="lrn-chip">${ic("sliders")}${esc(tx(B("Filters", "Bộ lọc")))}</span>
                        <span class="lrn-chip">${ic("search")}${esc(tx(B("Name, code or email…", "Tên, mã hoặc email…")))}</span>
                    </div>
                    <span class="lrn-chip b">${esc(tx(B("Department", "Phòng ban")))}: ${esc(tx(RUN.division))}</span>
                    <p class="lrn-note">${esc(N(RUN.employees) + SP + tx(B("people", "người")))}</p>
                </div>
                <div class="lrn-panel">
                    <div class="lrn-strip" data-coach="rd-fields">
                        <b>${ic("layers")}${esc(tx(B("Fields", "Trường")))}</b>
                        ${r.picked.map((p) => `<span class="lrn-chip ok">${esc(tx(p))}</span>`).join("")}
                    </div>
                    <div class="lrn-ztablewrap">
                    <table class="lrn-ztable" data-coach="rep-rd-grid">
                        <thead><tr><th>${esc(tx(B("Person", "Người")))}</th>${head}</tr></thead>
                        <tbody>${rows}</tbody>
                    </table>
                    </div>
                </div>
            </div>
            <div class="lrn-panel lrn-zdrawer" data-coach="rep-rd-reviewpanel">
                <h3>${ic("check-circle")}${esc(tx(B("Review your changes — drawn open", "Xem lại các thay đổi — đang mở sẵn")))}</h3>
                ${changes}
                <p class="lrn-note">${esc(tx(B("Applying sends them along the route", "Áp dụng sẽ gửi chúng theo lộ trình")))}${SP}“${
                    esc(tx(r.route))}”${DOT}${esc(tx(B("Sent for approval —", "Đã gửi phê duyệt —")))}${SP}${esc(r.approver)}</p>
                <div class="lrn-strip">
                    <button class="lrn-btn sm pri">${esc(tx(B("Apply", "Áp dụng")))}${SP}${N(r.changes)}${SP}${esc(tx(B("changes", "thay đổi")))}</button>
                    <button class="lrn-btn sm ghost">${ic("undo")}${esc(tx(B("Undo", "Hoàn tác")))}</button>
                </div>
            </div>`;
    },

    /* ------------------------------------------------ Settings › Group
       The `schemes` station's own screen: a pay scheme pays in its
       country's money, and the group is where two monies meet. */
    schemes() {
        const g = PRACTICE.group;
        const months = [B("Jan", "Th1"), B("Feb", "Th2"), B("Mar", "Th3"), B("Apr", "Th4"), B("May", "Th5"),
                        B("Jun", "Th6"), B("Jul", "Th7"), B("Aug", "Th8"), B("Sep", "Th9"), B("Oct", "Th10"),
                        B("Nov", "Th11"), B("Dec", "Th12")];
        const cells = g.strip.map((s, i) => `<span class="lrn-zcell ${s}">${esc(tx(months[i]))}</span>`).join("");
        const cos = g.companies.map((c) => `
            <div class="lrn-zco">
                <span class="lrn-chip">${esc(c.flag)}${DOT}${esc(c.cur)}</span>
                <b>${esc(c.name)}</b>
                <span class="lrn-sub2">${esc(N(c.people) + SP + tx(B("people", "người")) + DOT + N(c.schemes) + SP + tx(B("pay schemes", "chương trình lương")))}</span>
            </div>`).join("");
        const policies = g.policies.map((p, i) => `<span class="lrn-chip ${i === 0 ? "b" : ""}">${esc(tx(p))}</span>`).join("");
        return `
            <div class="lrn-zhead" data-coach="gp-head">
                <div><h3>${esc(tx(B("Your group", "Tập đoàn của bạn")))}</h3>
                    <span class="lrn-sub2">${esc(tx(B("The companies, currency and groupings every report and plan will use.",
                        "Các công ty, đồng tiền và các cách chia nhân sự mà mọi báo cáo và kế hoạch sẽ dùng.")))}</span></div>
                <span class="lrn-push"></span>
                <button class="lrn-btn sm ghost">${ic("clock")}${esc(tx(B("History", "Lịch sử")))}</button>
                <button class="lrn-btn sm pri">${esc(tx(B("Edit the group", "Sửa tập đoàn")))}</button>
            </div>
            <div class="lrn-panel" data-coach="gp-tree">
                <h3>${ic("landmark")}${esc(g.name)}${SP}<span class="lrn-chip b">${ic("banknote")}${esc(g.currency)}</span></h3>
                <div class="lrn-zcos">${cos}</div>
                <p class="lrn-note" data-coach="rep-gp-foot">${esc(tx(B(
                    "Nothing is stored in the group currency. Every figure keeps the money it was paid in and is converted when you look at it.",
                    "Không có gì được lưu bằng đồng tiền của tập đoàn. Mọi con số giữ nguyên đồng tiền đã trả và chỉ được quy đổi khi bạn xem.")))}</p>
            </div>
            <div class="lrn-panel" data-coach="gp-rates">
                <h3>${ic("banknote")}${esc(tx(B("Exchange rates", "Tỷ giá")))}</h3>
                <div class="lrn-kv2"><span>${esc(tx(B("How rates are picked", "Cách chọn tỷ giá")))}</span><b>${esc(tx(g.policy))}</b></div>
                <div class="lrn-strip">${policies}</div>
                <div class="lrn-zstrip"><b>SGD${SP}${ic("arrow-left-right")}${SP}VND</b>${cells}</div>
                <p class="lrn-note">${esc(tx(B(
                    "Green: a rate from that month. Amber: an older rate is used. Grey: no rate, so the figures stay in their own money. A change to a rate goes through approval.",
                    "Xanh: có tỷ giá của tháng đó. Vàng: dùng một tỷ giá cũ hơn. Xám: không có tỷ giá, nên số liệu giữ nguyên đồng tiền của nó. Thay đổi tỷ giá phải qua phê duyệt.")))}</p>
            </div>`;
    },

    /* ==========================================================================
       LEARN REFRESH step 4 — THE WIDER APP. Compact drawings of the real
       boards, fixture-driven (PRACTICE.*), carrying the product's own anchor
       names where the drawn element IS the product's element, and `rep-`
       names for what only a lesson needs. Workforce, Access and Compliance
       here; People › Pay, Plan and the Lifecycle boards below.
       ======================================================================= */

    /* ---------------------------------------------- Workforce › Today */
    wftoday() {
        const t = PRACTICE.wftoday;
        const tiles = t.tiles.map(([k, v]) => kpiTile("users", "", N(v), k)).join("");
        const needs = t.needs.map(([k, v]) => `<div class="lrn-kv2"><span>${esc(tx(k))}</span><b>${esc(N(v))}</b></div>`).join("");
        const clean = N(t.clean) + SP + tx(B("clean overtime — hours match the grid, under every limit, on an open day.",
            "tăng ca sạch — giờ khớp lưới, trong mọi giới hạn, vào ngày còn mở."));
        return `
            <div class="lrn-ywf">
                <div class="lrn-ywfmain">
                    <div class="lrn-zhead" data-coach="wf-today">
                        <h3>${ic("sun")}${esc(N(t.total))}${SP}${esc(tx(B("on the board", "trên bảng")))}</h3>
                        <span>${esc(tx(B("Updated", "Đã cập nhật")))} ${esc(t.updatedAt)}</span>
                        <span class="lrn-push"></span>
                        <span class="lrn-seg"><button aria-pressed="true">${esc(tx(B("Board", "Bảng")))}</button><button aria-pressed="false">${
                            esc(tx(B("Map", "Bản đồ")))}</button></span>
                    </div>
                    <div class="lrn-grid g5">${tiles}</div>
                    <p>${esc(tx(B("Team pulse", "Chỉ số đội nhóm")))} · ${esc(N(t.pulseCount))} ${esc(tx(B("ratings", "lượt đánh giá")))} · ${esc(N(t.pulseAverage))}/5</p>
                    <p class="lrn-note">${esc(tx(B("Who is in, who is late and who is out — today, for the teams you look after.",
                        "Ai có mặt, ai đi trễ, ai vắng — hôm nay, cho các nhóm bạn phụ trách.")))}</p>
                </div>
                <aside class="lrn-panel lrn-ydock" data-coach="wf-needs">
                    <h3>${ic("inbox")}${esc(tx(B("Needs you", "Cần bạn")))}</h3>
                    <span class="lrn-seg"><button aria-pressed="true">${esc(tx(B("My team", "Đội của tôi")))}</button><button aria-pressed="false">${
                        esc(tx(B("Organisation", "Tổ chức")))}</button></span>
                    ${needs}
                    <div class="lrn-yclean" data-coach="wf-clean">
                        <p class="lrn-note">${esc(clean)}</p>
                        <button class="lrn-btn sm pri">${ic("check-circle")}${esc(tx(B("Approve all", "Phê duyệt tất cả")))}${SP}${esc(N(t.clean))}${SP}${
                            esc(tx(B("clean", "sạch")))}</button>
                    </div>
                </aside>
            </div>`;
    },

    /* --------------------------------- Workforce › Time, Time Off, Overtime
       Three tabs drawn as three panels: the lesson walks all of them. */
    wftime() {
        const t = PRACTICE.wftime;
        const tabs = t.tabs.map((x, i) => `<button class="lrn-lens ${i === 0 ? "on" : ""}">${esc(tx(x))}${
            i === 2 ? `${SP}<span class="lrn-chip warn">${esc(N(t.exceptions))}</span>` : ""}</button>`).join("");
        const leave = t.leave.map((r) => `<div class="lrn-row"><span class="lrn-avatar">${esc(initial(r.name))}</span>
            <span><span class="lrn-nm">${esc(r.name)}</span><br><span class="lrn-sub2">${esc(tx(r.what))}</span></span>
            <span class="lrn-rr"><button class="lrn-btn sm pri">${esc(tx(B("Approve", "Duyệt")))}</button></span></div>`).join("");
        const ot = t.ot.map((r) => `<div class="lrn-row"><span class="lrn-avatar">${esc(initial(r.name))}</span>
            <span><span class="lrn-nm">${esc(r.name)}</span><br><span class="lrn-sub2">${esc(tx(r.what))}</span></span>
            <span class="lrn-rr">${r.near ? `<span class="lrn-chip warn">${esc(tx(B("Near the limit", "Gần giới hạn")))}</span>` : ""}</span></div>`).join("");
        const otn = t.otNumbers.map(([k, v]) => `<span><b>${esc(N(v))}</b>${SP}${esc(tx(k))}</span>`).join("");
        const caps = t.caps.map(([k, v]) => `<div class="lrn-kv2"><span>${esc(tx(k))}</span><b>${esc(v)}</b></div>`).join("");
        return `
            <div class="lrn-panel">
                <h3>${ic("clock")}${esc(tx(B("Time", "Chấm công")))}</h3>
                <div class="lrn-zmodes" data-coach="wf-time">${tabs}</div>
                <p class="lrn-note" data-coach="rep-wf-exc">${esc(tx(B(
                    "Exceptions are the days that did not add up: a missing check-out, a late start with no reason. Each one becomes a flag on Close.",
                    "Ngoại lệ là những ngày không khớp: thiếu giờ ra, đi trễ không lý do. Mỗi ngoại lệ thành một cờ cảnh báo ở tab Chốt kỳ.")))}</p>
            </div>
            <div class="lrn-grid g2 top">
                <div class="lrn-panel" data-coach="wf-leave-queue">
                    <div class="lrn-zhead" data-coach="wf-timeoff">
                        <h3>${ic("calendar")}${esc(tx(B("Time Off", "Nghỉ phép")))}</h3><span class="lrn-push"></span>
                        <button class="lrn-btn sm ghost">${ic("user-plus")}${esc(tx(B("Apply for leave", "Đăng ký nghỉ thay")))}</button>
                    </div>
                    <!-- TIMEOFF2 P5: Time Off opens in six tabs; the queue is
                         on Overview. -->
                    <div class="lrn-strip">
                        <span class="lrn-chip b">${esc(tx(B("Overview", "Tổng quan")))}</span>
                        <span class="lrn-chip">${esc(tx(B("Balances", "Số dư")))}</span>
                        <span class="lrn-chip">${esc(tx(B("Leave calendar", "Lịch nghỉ phép")))}</span>
                        <span class="lrn-chip">${esc(tx(B("Holiday calendar", "Lịch ngày lễ")))}</span>
                        <span class="lrn-chip">${esc(tx(B("Leave records", "Sổ nghỉ phép")))}</span>
                        <span class="lrn-chip">${esc(tx(B("Reports", "Báo cáo")))}</span>
                    </div>
                    <span class="lrn-sub2">${esc(tx(B("Approval queue", "Hàng chờ phê duyệt")))}</span>
                    <!-- FILTER wave 7 (2026-10-31): the queue sits on the
                         shared filter panel. View tabs (Waiting for approval
                         first, the queue as it always was), the Filters
                         button and the search. -->
                    <div class="lrn-strip" data-coach="wf-leave-filters">
                        <span class="lrn-chip b">${esc(tx(B("Waiting for approval", "Chờ phê duyệt")))}</span>
                        <span class="lrn-chip">${esc(tx(B("Backdated requests", "Đơn nộp muộn")))}</span>
                        <span class="lrn-chip">${ic("sliders")}${esc(tx(B("Filters", "Bộ lọc")))}</span>
                        <span class="lrn-chip">${ic("search")}${esc(tx(B("Find a name, a leave type or a note", "Tìm tên, loại nghỉ phép hoặc ghi chú")))}</span>
                    </div>
                    <div class="lrn-rows">${leave}</div>
                </div>
                <div class="lrn-panel" data-coach="wf-overtime">
                    <h3>${ic("zap")}${esc(tx(B("Overtime", "Tăng ca")))}</h3>
                    <div class="lrn-ynums">${otn}</div>
                    <div data-coach="wf-ot-queue">
                        <span class="lrn-sub2">${esc(tx(B("Approval queue", "Hàng chờ duyệt")))}</span>
                        <!-- FILTER wave 8 (2026-10-31): the queue sits on the
                             shared filter panel: view tabs (To approve first),
                             the Filters button and the search. -->
                        <div class="lrn-strip" data-coach="wf-ot-filters">
                            <span class="lrn-chip b">${esc(tx(B("To approve", "Chờ duyệt")))}</span>
                            <span class="lrn-chip">${esc(tx(B("This week", "Tuần này")))}</span>
                            <span class="lrn-chip">${ic("sliders")}${esc(tx(B("Filters", "Bộ lọc")))}</span>
                            <span class="lrn-chip">${ic("search")}${esc(tx(B("Search a name, a department or a reason", "Tìm theo tên, phòng ban hoặc lý do")))}</span>
                        </div>
                        <div class="lrn-rows">${ot}</div>
                    </div>
                    <div class="lrn-yrules" data-coach="wf-ot-rules">${caps}</div>
                </div>
            </div>`;
    },

    /* ---------------------------------------------- Workforce › Close
       The replica a learner can press: flags, the payroll handoff, and the
       lock that stays grey until every flag has an answer. */
    wfclose() {
        const c = PRACTICE.wfclose;
        const flags = c.flags.map((f, i) => `
            <div class="lrn-row" ${i === 0 ? ATTR_WF_FLAG : ""}>
                <span class="lrn-chip warn">${esc(tx(f.kind))}</span>
                <span><span class="lrn-nm">${esc(f.name)}</span><br><span class="lrn-sub2">${esc(tx(f.day))}</span></span>
                <span class="lrn-rr">
                    <button class="lrn-btn sm ghost" ${i === 0 ? ATTR_WF_FIX : ""}>${esc(tx(B("Fix", "Điều chỉnh")))}</button>
                    <button class="lrn-btn sm" ${i === 0 ? ATTR_WF_ASIS : ""}>${esc(tx(B("Approve as-is", "Phê duyệt nguyên trạng")))}</button>
                </span>
            </div>`).join("");
        const hand = c.handoff.map(([k, v]) => `<div class="lrn-kv2"><span>${esc(tx(k))}</span><b>${esc(v)}</b></div>`).join("");
        return `
            <div class="lrn-zhead" data-coach="wf-close">
                <h3>${ic("lock")}${esc(tx(c.week))}</h3>
                <span class="lrn-chip warn">${esc(N(c.flags.length))}${SP}${esc(tx(B("flagged", "bị gắn cờ")))}</span>
            </div>
            <div class="lrn-ywf">
                <div class="lrn-panel lrn-ywfmain" data-coach="wf-close-flags">
                    <div class="lrn-zhead"><b>${esc(tx(B("Flags this week", "Cờ cảnh báo tuần này")))}</b><span class="lrn-push"></span>
                        <button class="lrn-btn sm ghost">${esc(tx(B("Review all", "Xem lại tất cả")))}${SP}${esc(N(c.flags.length))}</button></div>
                    <div class="lrn-rows">${flags}</div>
                </div>
                <aside class="lrn-panel lrn-ydock" data-coach="wf-close-handoff">
                    <h3>${ic("send")}${esc(tx(B("Payroll handoff", "Chuyển giao tiền lương")))}</h3>
                    ${hand}
                    <button class="lrn-btn pri" disabled="disabled" data-coach="wf-close-lock">${ic("lock")}${
                        esc(tx(B("Lock week & send to payroll", "Khóa tuần và gửi vào bảng lương")))}</button>
                    <p class="lrn-note">${esc(tx(B("Clear or review every flag first.", "Hãy xử lý hoặc xem lại mọi cờ cảnh báo trước.")))}</p>
                    <div class="lrn-ylocked" data-coach="rep-wf-locked">${ic("check-circle")}<span><b>${esc(tx(B("Week locked", "Tuần bị khóa")))}</b>${SP}${
                        esc(tx(B("— what it looks like afterwards. Reopen… asks for a reason.", "— trông như thế này sau khi khoá. Mở lại… sẽ hỏi lý do.")))}</span></div>
                </aside>
            </div>`;
    },

    /* ------------------------------------ Settings › Access & delegation */
    access() {
        /* LEARN REFRESH step 5: biz_access has Vietnamese now (vi_VN.po), so
           the drawing speaks the reader's language like the real screen. */
        const a = PRACTICE.access;
        const tabs = [B("Roles", "Vai trò"), B("People", "Nhân sự"), B("Screens", "Màn hình"), B("Hand-overs", "Bàn giao")]
            .map((x, i) => `<button class="lrn-lens ${i === 0 ? "on" : ""}">${esc(tx(x))}</button>`).join("");
        const roles = a.roles.map((r) => `
            <div class="lrn-yrole">
                <b>${ic("key")}${esc(tx(r.name))}</b>
                <span class="lrn-sub2">${esc(tx(r.line))}</span>
                <span class="lrn-chip">${ic("users")}${esc(tx(B("Held by", "Đang giữ:")))}${SP}${esc(N(r.held))}</span>
            </div>`).join("");
        return `
            <div class="lrn-zhead" data-coach="ac-head">
                <h3>${ic("key")}${esc(tx(B("Access", "Quyền truy cập")))}</h3>
                <span class="lrn-push"></span>
                <button class="lrn-btn sm ghost" data-coach="ac-seeas">${ic("eye")}${esc(tx(B("See it as", "Xem như")))}</button>
                <button class="lrn-btn sm ghost">${esc(tx(B("Who holds what", "Ai giữ quyền gì")))}</button>
                <button class="lrn-btn sm" data-coach="ac-handover">${ic("repeat")}${esc(tx(B("Hand my access over", "Bàn giao quyền của tôi")))}</button>
                <button class="lrn-btn sm pri" data-coach="ac-newrole">${ic("plus")}${esc(tx(B("New role", "Vai trò mới")))}</button>
            </div>
            <div class="lrn-zmodes" data-coach="ac-tabs">${tabs}</div>
            <div class="lrn-yroles" data-coach="ac-rolecard">${roles}</div>
            <div class="lrn-panel lrn-zdialog" data-coach="rep-ac-handover">
                <h3>${ic("repeat")}${esc(tx(B("Hand my access over", "Bàn giao quyền của tôi")))}${SP}·${SP}${esc(tx(B("drawn open", "đang mở sẵn")))}</h3>
                <div class="lrn-kv2"><span>${esc(tx(B("Who", "Ai")))}</span><b>${esc(a.handover.to)}</b></div>
                <div class="lrn-kv2"><span>${esc(tx(B("What", "Nội dung")))}</span><b>${esc(tx(B("All my roles", "Tất cả vai trò của tôi")))}</b></div>
                <div class="lrn-kv2"><span>${esc(tx(B("Until", "Đến ngày")))}</span><b>${esc(a.handover.until)}</b></div>
                <p class="lrn-note">${esc(tx(B("Taken back automatically the morning after the end date.",
                    "Tự động thu hồi vào sáng hôm sau ngày kết thúc.")))}</p>
                <button class="lrn-btn sm pri">${esc(tx(B("Hand it over", "Bàn giao")))}</button>
            </div>`;
    },

    /* ------------------------------------------ Settings › Form builder
       FORM STUDIO (2026-11-20; FS-10 caught up with FS-7) — pb_form_studio's
       Field library as field_library.xml draws it: the title and its line,
       the six numbers (grey at zero; field_library.js kpis), the one filter
       bar (Find a field; All / Own fields / Standard fields / Hidden / On My
       Payobook; All record types / Employee / Contract; Any Country of Work;
       the count), one row a field — own fields first, then the standard ones
       (Field, Record type, Type, Appears in, Filled, Who can see, Countries,
       My Payobook, Used by, Edit / Delete) — and the line on what cannot take
       a field. The two own fields are the payobook demo's kept ones (DEMO
       Shirt size, DEMO Parking bay). The anchors are the product's own
       (fb-*), laid on the real template by pb_form_studio_reach. */
    formbuilder() {
        const f = PRACTICE.formbuilder;
        const rt = (r) => r.rt === "contract" ? B("Contract", "Hợp đồng") : B("Employee", "Nhân viên");
        const WHERE = { screen: B("Screen", "Màn hình"), lists: B("Lists", "Danh sách"),
                        formulas: B("Formulas", "Công thức"), portal: B("My Payobook", "My Payobook") };
        const std = f.std || [];
        const kpis = [
            ["sparkles", f.rows.length, B("Custom fields", "Trường tuỳ chỉnh")],
            ["calculator", f.rows.filter((r) => r.where.includes("formulas")).length, B("Feed pay formulas", "Dùng trong công thức lương")],
            ["table", f.rows.filter((r) => r.where.includes("lists")).length, B("Shown in lists", "Hiện trong danh sách")],
            ["eye", f.rows.filter((r) => !r.where.length).length, B("Not on any screen", "Không có trên màn hình nào")],
            ["eye", std.filter((r) => r.hidden).length, B("Standard fields hidden", "Trường chuẩn đã ẩn")],
            ["file-signature", std.filter((r) => r.renamed).length, B("Standard fields renamed", "Trường chuẩn đã đổi tên")],
        ].map(([icon, v, l]) => kpiTile(icon, "", N(v), l)).join("");
        const head = [B("Field", "Trường"), B("Record type", "Loại hồ sơ"), B("Type", "Kiểu"), B("Appears in", "Xuất hiện ở"),
                      B("Filled", "Đã điền"), B("Who can see", "Ai được xem"), B("Countries", "Quốc gia"),
                      B("My Payobook", "My Payobook"), B("Used by", "Được dùng bởi"), ""]
            .map((h) => `<th>${esc(tx(h))}</th>`).join("");
        const edit = `<button class="lrn-btn sm ghost">${esc(tx(B("Edit", "Sửa")))}</button>`;
        const own = f.rows.map((r) => {
            const where = r.where.concat(r.portal ? ["portal"] : [])
                .map((w) => `<span class="lrn-chip ok">${esc(tx(WHERE[w]))}</span>`).join("");
            return `<tr>
                <td><b>${esc(tx(r.label))}</b><br><span class="lrn-sub2">${esc(tx(B("Field code", "Mã trường")))}${SP}<code>${esc(r.code)}</code></span></td>
                <td>${esc(tx(rt(r)))}</td>
                <td>${esc(tx(r.kind))}${r.opts ? `<br><span class="lrn-sub2">${esc(r.opts)}</span>` : ""}</td>
                <td>${where}</td>
                <td>${esc(N(r.filled))}${SP}/${SP}${esc(N(r.of))}</td>
                <td>${esc(tx(B("HR staff and administrators", "Nhân sự và quản trị viên")))}</td>
                <td>${esc(r.countries ? tx(r.countries) : tx(B("All countries", "Mọi quốc gia")))}</td>
                <td>${esc(tx(r.portal || B("Not shown", "Không hiển thị")))}</td>
                <td>${r.used ? `<b>${esc(N(r.used))}</b>` : "—"}</td>
                <td>${edit}
                    <button class="lrn-btn sm ghost" aria-label="${esc(tx(B("Delete", "Xoá")))}">${ic("trash-2")}</button></td>
            </tr>`;
        }).join("");
        const stdRows = std.map((r) => `<tr>
                <td><b>${esc(tx(r.label))}</b><br><span class="lrn-sub2">${esc(tx(B("Field code", "Mã trường")))}${SP}<code>${esc(r.code)}</code></span></td>
                <td>${esc(tx(rt(r)))}</td>
                <td>${esc(tx(r.kind))}</td>
                <td><span class="lrn-chip ok">${esc(tx(B("Standard field", "Trường chuẩn")))}</span><br><span class="lrn-sub2">${esc(tx(r.tab))}</span></td>
                <td>—</td>
                <td>${esc(tx(B("As the product decides", "Theo mặc định")))}</td>
                <td>${esc(tx(B("All countries", "Mọi quốc gia")))}</td>
                <td>${esc(tx(B("Not shown", "Không hiển thị")))}</td>
                <td>${r.locked ? `<span class="lrn-chip">${ic("shield-check")}${esc(tx(B("Always shown", "Luôn hiển thị")))}</span>` : "—"}</td>
                <td>${edit}</td>
            </tr>`).join("");
        const count = f.rows.length + std.length;
        return `
            <div class="lrn-zhead" data-coach="fb-head">
                <div><h3>${ic("sparkles")}${esc(tx(B("Form builder", "Trình tạo biểu mẫu")))}</h3>
                <p class="lrn-note">${esc(tx(B("Your own fields and the standard ones: where they appear, how filled they are, what uses them, and which standard fields are hidden or renamed.",
                    "Trường riêng và trường chuẩn: hiện ở đâu, đã điền bao nhiêu, cái gì dùng chúng, và trường chuẩn nào đã ẩn hoặc đổi tên.")))}</p></div>
            </div>
            <div class="lrn-grid g6" data-coach="fb-kpis">${kpis}</div>
            <div class="lrn-strip" data-coach="fb-filters">
                <span class="lrn-chip">${ic("search")}${esc(tx(B("Find a field", "Tìm trường")))}</span>
                <span class="lrn-chip b">${esc(tx(B("All", "Tất cả")))}</span>
                <span class="lrn-chip">${esc(tx(B("Own fields", "Trường riêng")))}</span>
                <span class="lrn-chip">${esc(tx(B("Standard fields", "Trường chuẩn")))}</span>
                <span class="lrn-chip">${esc(tx(B("Hidden", "Đã ẩn")))}</span>
                <span class="lrn-chip">${esc(tx(B("On My Payobook", "Trên My Payobook")))}</span>
                <span class="lrn-chip b">${esc(tx(B("All record types", "Mọi loại hồ sơ")))}</span>
                <span class="lrn-chip">${esc(tx(B("Employee", "Nhân viên")))}</span>
                <span class="lrn-chip">${esc(tx(B("Contract", "Hợp đồng")))}</span>
                <span class="lrn-chip">${ic("globe")}${esc(tx(B("Any Country of Work", "Mọi quốc gia làm việc")))}</span>
                <span class="lrn-push"></span>
                <span class="lrn-sub2">${esc(tx(B(count + " fields", count + " trường")))}</span>
            </div>
            <div class="lrn-panel" data-coach="fb-table">
                <div class="lrn-ztablewrap"><table class="lrn-ztable"><thead><tr>${head}</tr></thead><tbody>${own}${stdRows}</tbody></table></div>
            </div>
            <p class="lrn-note" data-coach="fb-foot"><b>${esc(tx(B("Payslips, payslip lines and government returns cannot take custom fields:",
                "Phiếu lương, dòng phiếu lương và tờ khai nộp cơ quan nhà nước không nhận trường tuỳ chỉnh:")))}</b>${SP}${
                esc(tx(B("their shape is fixed by the pay scheme and the official file formats.",
                    "hình dạng của chúng do chương trình lương và mẫu tệp chính thức quy định.")))}</p>`;
    },

    /* ------------------------------------------ Insights › Build a report
       DOCSTUDIO R (2026-11-26) — pb_report_builder's builder view as
       report_builder.xml draws it: the top bar (name, Undo, Share, Make a
       copy, Delete, Excel, My Excel layout, PDF, Save), the field list (Each
       row is, Find a field, People fields and Counts from other areas, the
       key hints), the filter bar (a filter written as a sentence, the
       period, Group by, Summary only, the row count) and the table, grouped
       by Department with a Sum on one count. The anchors are the product's
       own (rb-*), laid on report_builder.xml itself. */
    reportbuilder() {
        const r = PRACTICE.reportbuilder;
        const f = (label, on) => `<div class="lrn-ddf ${on ? "on" : ""}"><span>${esc(tx(label))}</span>${ic(on ? "check" : "plus")}</div>`;
        const own = [[B("Name", "Tên"), true], [B("Department", "Phòng ban"), true],
                     [B("Country of Work", "Quốc gia làm việc"), true], [B("Start date", "Ngày bắt đầu"), false]]
            .map(([l, on]) => f(l, on)).join("");
        const counts = [[B("Time off days taken", "Số ngày nghỉ đã dùng"), true], [B("Days attended", "Số ngày đi làm"), true],
                        [B("Assets held now", "Tài sản đang giữ"), false]]
            .map(([l, on]) => f(l, on)).join("");
        const heads = [B("Name", "Tên"), B("Department", "Phòng ban"), B("Country of Work", "Quốc gia làm việc")]
            .map((h) => `<th>${esc(tx(h))}</th>`).join("");
        const off = r.rows.reduce((a, x) => a + x[1], 0);
        const rows = r.rows.map(([k, days, att]) => `<tr><td>${esc(EMP[k].name)}</td><td>${esc(tx(EMP[k].dept))}</td>
            <td>${esc(tx(B("Vietnam", "Việt Nam")))}</td><td class="c">${esc(N(days))}</td><td class="c">${esc(N(att))}</td></tr>`).join("");
        return `
            ${rbTopBar()}
            <div class="lrn-dd2">
                <aside class="lrn-panel lrn-ddside">
                    <button class="lrn-btn sm ghost" data-coach="rb-rowis"><span class="lrn-sub2">${esc(tx(B("Each row is", "Mỗi dòng là")))}</span>${
                        SP}${ic("users")}<b>${esc(tx(B("People", "Nhân sự")))}</b>${ic("chevron-down")}</button>
                    <span class="lrn-chip">${ic("search")}${esc(tx(B("Find a field", "Tìm trường")))}${SP}<kbd>/</kbd></span>
                    <div data-coach="rb-fields">
                        <div class="lrn-ddsec">${esc(tx(B("People fields", "Trường của Nhân sự")))}</div>${own}
                        <div class="lrn-ddsec">${esc(tx(B("Counts from other areas", "Số liệu từ các mục khác")))}</div>${counts}
                    </div>
                    <span class="lrn-sub2"><kbd>/</kbd>${SP}${esc(tx(B("find", "tìm")))}${DOT}<kbd>Enter</kbd>${SP}${esc(tx(B("add", "thêm")))}${DOT}<kbd>⌘S</kbd>${SP}${esc(tx(B("save", "lưu")))}${DOT}<kbd>⌘Z</kbd>${SP}${esc(tx(B("undo", "hoàn tác")))}</span>
                </aside>
                <div>
                    <div class="lrn-panel" data-coach="rb-bar">
                        <div class="lrn-strip">
                            ${ic("filter")}<span class="lrn-chip b">${esc(tx(B("Country of Work is one of Vietnam", "Quốc gia làm việc là một trong Việt Nam")))}${ic("x")}</span>
                            <button class="lrn-chip">${ic("plus")}${esc(tx(B("Filter", "Lọc")))}</button>
                            ${ic("calendar")}<span class="lrn-chip">${esc(tx(B("This year", "Năm nay")))}${ic("chevron-down")}</span>
                            <span class="lrn-sub2">${esc(tx(B("by", "theo")))}</span><span class="lrn-chip">${esc(tx(B("Counts only", "Chỉ cho số liệu")))}${ic("chevron-down")}</span>
                        </div>
                        <div class="lrn-strip">
                            ${ic("layers")}<span class="lrn-chip b">${esc(tx(B("Group by", "Nhóm theo")))}${SP}${esc(tx(B("Department", "Phòng ban")))}${ic("x")}</span>
                            <span class="lrn-chip">${esc(tx(B("Group by…", "Nhóm theo…")))}</span>
                            <span class="lrn-ddsw"><i></i>${esc(tx(B("Summary only", "Chỉ xem tóm tắt")))}</span>
                            <span class="lrn-push"></span><b>${esc(N(r.rows.length))}</b><span class="lrn-sub2">${esc(tx(B("rows", "dòng")))}</span>
                        </div>
                    </div>
                    <div class="lrn-panel" data-coach="rb-table">
                        <div class="lrn-ztablewrap"><table class="lrn-ztable"><thead><tr>${heads}
                            <th>${esc(tx(B("Time off days taken", "Số ngày nghỉ đã dùng")))}${SP}<span class="lrn-chip">${esc(tx(B("Sum", "Tổng")))}</span>${ic("chevron-down")}</th>
                            <th>${esc(tx(B("Days attended", "Số ngày đi làm")))}${ic("chevron-down")}</th></tr></thead>
                            <tbody><tr class="lrn-zarea"><td colspan="3">${ic("chevron-down")}${esc(tx(EMP.mai.dept))}${SP}${esc(N(r.rows.length))}</td><td class="c">${esc(N(off))}</td><td></td></tr>
                            ${rows}
                            <tr class="lrn-zarea"><td colspan="3">${esc(tx(B("Total", "Tổng")))}</td><td class="c">${esc(N(off))}</td><td></td></tr></tbody>
                        </table></div>
                    </div>
                </div>
            </div>`;
    },

    /* ------------------- Insights › Build a report › My Excel layout
       DOCSTUDIO X (2026-11-26) — pb_excel_layout's button in the report's
       top bar, its list drawn open with no layout yet, then the set-up
       dialog in its ready state: the three steps, the customer's own sheet
       (their title rows and own headings kept; the area the figures fill
       lit, the values it replaces struck through), the outline chip, the
       fields on the right and the footer. Last, the Explorer's Send
       regularly drawer with its Send as row. Anchors xl-* are the product's
       own, laid on excel_layout.xml. */
    excellayout() {
        const x = PRACTICE.excellayout;
        const r = PRACTICE.reportbuilder;
        const letters = ["A", "B", "C", "D", "E", "F"];
        const cell = (row, col) => {
            if (row === 1 && col === 0) {
                return `<td><b>DEMO Hoa Sen board pack</b></td>`;
            }
            if (row === 2 && col === 0) {
                return `<td>${esc(tx(B("Days off and days in, this year", "Days off and days in, this year")))}</td>`;
            }
            if (row === 5 && col >= 1 && col <= 4) {
                return `<td class="head">${esc(x.heads[col - 1])}</td>`;
            }
            if (row >= 6 && row <= 9 && col >= 1 && col <= 4) {
                const data = r.rows[row - 6];
                const val = [EMP[data[0]].name, tx(EMP[data[0]].dept), N(data[1]), N(data[2])][col - 1];
                return `<td class="hot old ${row === 6 && col === 1 ? "start" : ""}">${esc(val)}</td>`;
            }
            if (row === 11 && col === 3) {
                return `<td><b>=SUM(D6:D9)</b></td>`;
            }
            return `<td></td>`;
        };
        const grid = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11].map((row) => `<tr><th>${row}</th>${letters.map((l, c) => cell(row, c)).join("")}</tr>`).join("");
        const step = (n, label, cls) => `<li class="${cls}"><span>${cls === "done" ? ic("check") : n}</span>${esc(tx(label))}</li>`;
        const outline = tx(B("4 columns × 4 rows from B6", "4 cột × 4 hàng từ B6"));
        return `
            ${rbTopBar()}
            <div class="lrn-panel" data-coach="xl-pop">
                <h3>${ic("file-spreadsheet")}${esc(tx(B("Your own Excel file, filled with these figures", "Tệp Excel của chính bạn, điền sẵn số liệu này")))}</h3>
                <p class="lrn-note">${esc(tx(B("Upload it once. Every download brings it back with fresh figures, in your own headings, formulas and charts.",
                    "Tải lên một lần. Mỗi lần tải về, bạn nhận lại tệp với số liệu mới, giữ nguyên tiêu đề, công thức và biểu đồ của bạn.")))}</p>
                <p class="lrn-note">${esc(tx(B("No layout yet. Bring the board pack you already use — headings, formulas, charts and macros stay exactly as they are.",
                    "Chưa có mẫu nào. Hãy mang bộ báo cáo bạn vẫn dùng — tiêu đề, công thức, biểu đồ và macro được giữ nguyên.")))}</p>
                <button class="lrn-btn sm pri">${ic("upload")}${esc(tx(B("Use my Excel layout", "Dùng mẫu Excel của tôi")))}</button>
            </div>
            <div class="lrn-panel">
                <h3>${esc(tx(B("Fill your own Excel file with these figures", "Điền số liệu này vào tệp Excel của chính bạn")))}</h3>
                <ol class="lrn-ddsteps" data-coach="xl-steps">${step(1, B("Your file", "Tệp của bạn"), "done")}${
                    step(2, B("Where the figures go", "Chỗ ghi số liệu"), "now")}${step(3, B("Try it and save", "Thử và lưu"), "")}</ol>
                <div class="lrn-ywf">
                    <div class="lrn-ywfmain" data-coach="xl-grid">
                        <div class="lrn-strip">${ic("file-spreadsheet")}<b>${esc(x.file)}</b><span class="lrn-sub2">${esc(tx(B("2 sheets", "2 trang tính")))}</span></div>
                        <div class="lrn-ztablewrap"><table class="lrn-ddgrid"><thead><tr><th></th>${letters.map((l) => `<th>${l}</th>`).join("")}</tr></thead><tbody>${grid}</tbody></table></div>
                        <div class="lrn-strip">${ic("crosshair")}<b>${esc(outline)}</b>
                            <span class="lrn-chip b">${esc(x.sheet)}</span><span class="lrn-chip">${esc(tx(B("Summary", "Summary")))}</span></div>
                        <p class="lrn-note">${ic("sparkles")}${esc(tx(B("Point your formulas and charts at whole columns or an Excel table so they pick up new rows.",
                            "Hãy cho công thức và biểu đồ trỏ tới cả cột hoặc một bảng Excel để chúng nhận cả các hàng mới.")))}</p>
                    </div>
                    <aside class="lrn-ydock" data-coach="xl-side">
                        <div class="lrn-kv2"><span>${esc(tx(B("Name", "Tên")))}</span><b>${esc(x.layout)}</b></div>
                        <div class="lrn-kv2"><span>${esc(tx(B("The figures start at", "Số liệu bắt đầu tại")))}</span><b>${ic("crosshair")}${esc(x.start)}</b></div>
                        <span class="lrn-sub2">${esc(tx(B("Click a cell in the grid, use the arrow keys, or type a cell like B6.",
                            "Bấm vào một ô trong lưới, dùng phím mũi tên, hoặc gõ một ô như B6.")))}</span>
                        <span class="lrn-ddsw"><i></i>${esc(tx(B("Write the column headings", "Ghi tiêu đề cột")))}</span>
                        <span class="lrn-sub2">${esc(tx(B("Your own headings stay; the figures start right at the cell.",
                            "Tiêu đề của bạn được giữ; số liệu bắt đầu ngay tại ô đó.")))}</span>
                        <span class="lrn-ddsw on"><i></i>${esc(tx(B("Share with everyone who can open this view", "Chia sẻ với mọi người mở được dạng xem này")))}</span>
                        <span class="lrn-sub2">${esc(tx(B("They get their own figures in it, never yours.", "Họ nhận số liệu của chính họ trong đó, không bao giờ là của bạn.")))}</span>
                    </aside>
                </div>
                <div class="lrn-strip" data-coach="xl-foot">
                    <button class="lrn-btn sm ghost">${esc(tx(B("Cancel", "Hủy")))}</button>
                    <span class="lrn-push"></span>
                    <button class="lrn-btn sm">${ic("download")}${esc(tx(B("Try it", "Thử ngay")))}</button>
                    <button class="lrn-btn sm pri">${ic("save")}${esc(tx(B("Save layout", "Lưu mẫu")))}</button>
                </div>
            </div>
            <div class="lrn-panel" data-coach="xl-sendas">
                <span class="lrn-sub2">${esc(tx(B("Explorer", "Khám phá dữ liệu")))}${ARROW}${esc(tx(B("Send regularly", "Gửi định kỳ")))}</span>
                <div class="lrn-strip"><b>${esc(tx(B("Send as", "Gửi dưới dạng")))}</b>
                    <span class="lrn-chip">${esc(tx(B("Standard Excel", "Excel chuẩn")))}</span>
                    <span class="lrn-chip b">${ic("file-spreadsheet")}${esc(x.layout)}</span></div>
                <p class="lrn-note">${esc(tx(B("Each person gets your file filled with their own figures. If it ever cannot be used, the standard Excel goes instead and the history says why.",
                    "Mỗi người nhận tệp của bạn với số liệu của chính họ. Nếu có lúc không dùng được, tệp Excel chuẩn sẽ được gửi thay và lịch sử ghi rõ lý do.")))}</p>
            </div>
            <div class="lrn-ddtail"></div>`;
    },

    /* ------------------------- Insights › Build a report › PDF (Design the PDF)
       DOCSTUDIO B (2026-11-26) — pb_report_pdf's designer as report_pdf.xml
       draws it: the top bar (Design the PDF, the report's name, the look it
       prints with, Save look, Download PDF), the options (Paper, Page,
       Columns, This look; Heading, Table and Footer shortened to their
       first lines) and the real first page on the right with its chips.
       Then the Explorer's Send as row with PDF in my look (pb_report_pdf_send).
       Anchors rp-* are the product's own. */
    reportpdf() {
        const r = PRACTICE.reportbuilder;
        const seg = (list, on) => list.map((l, i) => `<span class="lrn-chip ${i === on ? "b" : ""}">${esc(tx(l))}</span>`).join("");
        const cols = [[B("Name", "Tên"), "30%"], [B("Department", "Phòng ban"), "24%"], [B("Country of Work", "Quốc gia làm việc"), "18%"],
                      [B("Time off days taken", "Số ngày nghỉ đã dùng"), "14%"], [B("Days attended", "Số ngày đi làm"), "14%"]]
            .map(([l, w]) => `<div class="lrn-ddf on"><span>${ic("check")}${esc(tx(l))}</span><small>${esc(tx(B("Auto", "Tự động")))}${DOT}${w}</small></div>`).join("");
        const rows = r.rows.map(([k, days, att]) => `<tr><td>${esc(EMP[k].name)}</td><td>${esc(tx(EMP[k].dept))}</td>
            <td>${esc(tx(B("Vietnam", "Việt Nam")))}</td><td class="c">${esc(N(days))}</td><td class="c">${esc(N(att))}</td></tr>`).join("");
        return `
            ${rbTopBar()}
            <div class="lrn-panel">
                <div class="lrn-zhead" data-coach="pd-top">
                    <div><span class="lrn-sub2">${esc(tx(B("Design the PDF", "Thiết kế bản PDF")))}</span><h3>${ic("file-text")}${esc(r.name)}</h3></div>
                    <span class="lrn-chip">${esc(tx(B("Standard look", "Kiểu trình bày chuẩn")))}</span>
                    <span class="lrn-push"></span>
                    <button class="lrn-btn sm ghost">${ic("save")}${esc(tx(B("Save look", "Lưu kiểu")))}</button>
                    <button class="lrn-btn sm pri">${ic("download")}${esc(tx(B("Download PDF", "Tải PDF")))}</button>
                </div>
                <div class="lrn-dd2">
                    <aside class="lrn-ddside">
                        <div data-coach="pd-paper"><div class="lrn-ddsec">${esc(tx(B("Paper", "Giấy")))}</div>
                            <div class="lrn-strip">${seg([EN("A4"), EN("A3")], 0)}</div>
                            <div class="lrn-strip">${seg([B("Fit", "Vừa trang"), B("Upright", "Đứng"), B("Sideways", "Nằm ngang")], 0)}</div>
                            <span class="lrn-sub2">${esc(tx(B("Fit turns the page sideways when more than 7 columns print.", "Vừa trang sẽ xoay ngang trang khi in hơn 7 cột.")))}</span></div>
                        <div data-coach="pd-page"><div class="lrn-ddsec">${esc(tx(B("Page", "Trang")))}</div>
                            <span class="lrn-ddsw on"><i></i>${esc(tx(B("Company letterhead", "Tiêu đề thư của công ty")))}</span>
                            <div class="lrn-strip">${seg([B("Clean", "Gọn gàng"), B("Classic serif", "Có chân cổ điển")], 0)}</div>
                            <div class="lrn-strip">${seg([EN("10"), EN("11"), EN("12"), EN("13"), EN("14")], 1)}</div></div>
                        <div class="lrn-ddsec">${esc(tx(B("Heading", "Tiêu đề")))}${DOT}${esc(tx(B("Table", "Bảng")))}${DOT}${esc(tx(B("Footer", "Chân trang")))}</div>
                        <span class="lrn-ddsw on"><i></i>${esc(tx(B("Group headings and subtotals, as on screen", "Tiêu đề nhóm và tổng phụ, như trên màn hình")))}</span>
                        <span class="lrn-ddsw on"><i></i>${esc(tx(B("Printed on (date) by (your name)", "In lúc (ngày) bởi (tên bạn)")))}</span>
                        <div data-coach="pd-cols"><div class="lrn-ddsec">${esc(tx(B("Columns", "Cột")))}${SP}5/5</div>${cols}
                            <span class="lrn-sub2">${esc(tx(B("Drag a column edge on the page to change its width.", "Kéo mép cột trên trang để đổi độ rộng.")))}</span></div>
                        <div data-coach="pd-look"><div class="lrn-ddsec">${esc(tx(B("This look", "Kiểu này")))}</div>
                            <span class="lrn-ddsw"><i></i>${esc(tx(B("Everyone who opens this report prints with it", "Mọi người mở báo cáo này đều in theo kiểu này")))}</span>
                            <span class="lrn-sub2">${ic("star")}${esc(tx(B("Use this look for every new report", "Dùng kiểu này cho mọi báo cáo mới")))}</span></div>
                    </aside>
                    <div data-coach="pd-stage">
                        <div class="lrn-strip"><span class="lrn-chip">${esc(tx(B("1 page", "1 trang")))}</span>
                            <span class="lrn-chip">${esc(N(r.rows.length))}${SP}${esc(tx(B("rows", "dòng")))}</span>
                            <span class="lrn-chip">A4${DOT}${esc(tx(B("Upright (fit)", "Đứng (vừa trang)")))}</span></div>
                        <div class="lrn-ddpaper">
                            <div class="lrn-ddlh">${ic("home")}<span><b>Hoa Sen Retail Co.</b><br>${esc(tx(B("Hà Nội, Vietnam", "Hà Nội, Việt Nam")))}</span></div>
                            <b>${esc(r.name)}</b>
                            <p class="lrn-sub2">${esc(tx(B("This year · Country of Work is one of Vietnam", "Năm nay · Quốc gia làm việc là một trong Việt Nam")))}</p>
                            <table class="lrn-ztable"><thead><tr><th>${esc(tx(B("Name", "Tên")))}</th><th>${esc(tx(B("Department", "Phòng ban")))}</th>
                                <th>${esc(tx(B("Country of Work", "Quốc gia làm việc")))}</th><th>${esc(tx(B("Time off days taken", "Số ngày nghỉ đã dùng")))}</th>
                                <th>${esc(tx(B("Days attended", "Số ngày đi làm")))}</th></tr></thead><tbody>${rows}</tbody></table>
                            <p class="lrn-sub2">${esc(tx(B("Printed on 26/11/2026 by Demo User · Page 1 of 1", "In lúc 26/11/2026 bởi Demo User · Trang 1 / 1")))}</p>
                        </div>
                        <p class="lrn-note">${esc(tx(B("Drag the edge between two column headings to make a column wider. Download PDF gives the true file.",
                            "Kéo mép giữa hai tiêu đề cột để làm cột rộng hơn. Tải PDF để có tệp thật.")))}</p>
                    </div>
                </div>
            </div>
            <div class="lrn-panel">
                <span class="lrn-sub2">${esc(tx(B("Explorer", "Khám phá dữ liệu")))}${ARROW}${esc(tx(B("Send regularly", "Gửi định kỳ")))}</span>
                <div class="lrn-strip"><b>${esc(tx(B("Send as", "Gửi dưới dạng")))}</b>
                    <span class="lrn-chip">${esc(tx(B("Standard Excel", "Excel chuẩn")))}</span>
                    <span class="lrn-chip b" data-coach="pd-sendpdf">${ic("file-text")}${esc(tx(B("PDF in my look", "PDF theo kiểu của tôi")))}</span></div>
                <p class="lrn-note">${esc(tx(B("Each person gets a PDF of their own figures, printed in your look for this view. If it ever cannot be made, the standard Excel goes instead and the history says why.",
                    "Mỗi người nhận một bản PDF với số liệu của riêng họ, in theo kiểu của bạn cho chế độ xem này. Nếu không tạo được, bản Excel chuẩn sẽ được gửi thay và lịch sử ghi lý do.")))}</p>
            </div>
            <div class="lrn-ddtail"></div>`;
    },

    /* ------------------------------------------- Settings › HR › Documents
       DOCSTUDIO F + A1 (2026-11-26) — pb_doc_studio's gallery as
       doc_studio.xml draws it: the hero (Documents, its line, New document),
       the coach line, the search and the kind chips with counts, then the
       groups (Hiring first, a letter group, Certificates) with one card a
       document: the paper thumbnail, the name, Your wording / Built-in
       wording, who it is for, the languages, the Copy badge, and the line on
       what an offer letter or a certificate prints for (pb_doc_studio_hiring,
       pb_doc_studio_me). The experience letter's menu is drawn open. Anchors
       ds-* / dh-* / dm-* are the product's own. */
    docstudio() {
        const d = PRACTICE.docstudio;
        const tag = (edited) => edited
            ? `<span class="lrn-chip b">${ic("pencil")}${esc(tx(B("Your wording", "Nội dung của bạn")))}</span>`
            : `<span class="lrn-chip">${esc(tx(B("Built-in wording", "Nội dung có sẵn")))}</span>`;
        const card = (c) => `
            <div class="lrn-panel">
                <div class="lrn-ddpaper"><span class="lrn-sub2">${esc(tx(c.snip))}</span></div>
                <b>${esc(c.name)}</b>${c.copy ? `${SP}<span class="lrn-chip">${ic("copy")}${esc(tx(B("Copy", "Bản sao")))}</span>` : ""}
                <div class="lrn-strip">${tag(c.edited)}</div>
                <span class="lrn-sub2">${ic("users")}${esc(tx(B("For", "Cho")))}${SP}${esc(tx(c.forWho))}${DOT}${ic("languages")}${esc(c.langs)}</span>
                ${c.prints ? `<p class="lrn-note" ${c.prints.attr}>${ic(c.prints.icon)}${esc(tx(c.prints.what))}${SP}<b>${esc(tx(c.prints.uses))}</b></p>` : ""}
                ${c.menu ? `<div class="lrn-strip"><span class="lrn-chip">${ic("pencil")}${esc(tx(B("Open", "Mở")))}</span><span class="lrn-chip">${ic("copy")}${esc(tx(B("Make a copy for…", "Tạo bản sao cho…")))}</span>
                    <span class="lrn-chip">${esc(tx(B("Switch off", "Tắt")))}</span><span class="lrn-chip">${ic("rotate-ccw")}${esc(tx(B("Put back the built-in wording", "Khôi phục nội dung có sẵn")))}</span></div>` : ""}
            </div>`;
        const groups = [
            [B("Hiring", "Tuyển dụng"), "briefcase", [{ name: d.offer, edited: false, forWho: B("Vietnam", "Việt Nam"), langs: "EN VI",
                snip: B("Dear Trần Thu Hà, we are pleased to offer you…", "Kính gửi Trần Thu Hà, chúng tôi vui mừng…"),
                prints: { attr: ATTR_DH_PRINTS, icon: "briefcase", what: B("Printed when an offer is prepared in Hiring", "Được in khi soạn lời mời trong Tuyển dụng"),
                          uses: B("Used by 2 offers", "Dùng cho 2 lời mời") } }]],
            [B("Leaving", "Nghỉ việc"), "log-out", [
                { name: d.letter, edited: true, forWho: B("Everyone", "Mọi người"), langs: "EN VI", menu: true,
                  snip: B("This is to confirm that Nguyễn Thị Mai worked with us…", "Xác nhận Nguyễn Thị Mai đã làm việc tại công ty…") },
                { name: d.copy, edited: true, copy: true, forWho: B("Indonesia", "Indonesia"), langs: "EN ID",
                  snip: B("This is to confirm that…", "Xác nhận rằng…") }]],
            [B("Certificates", "Giấy xác nhận"), "award", [{ name: d.cert, edited: false, forWho: B("Everyone", "Mọi người"), langs: "EN VI ID",
                snip: B("We confirm that Nguyễn Thị Mai is employed…", "Chúng tôi xác nhận Nguyễn Thị Mai đang làm việc…"),
                prints: { attr: ATTR_DM_PRINTS, icon: "award", what: B("Printed at once when an employee asks for it on My Payobook", "Được in ngay khi nhân viên yêu cầu trên My Payobook"),
                          uses: B("Issued 3 times", "Đã cấp 3 lần") } }]],
            /* A document the practice company made itself from a blank page
               (New document › Show it under Other). */
            [B("Other", "Khác"), "file-text", [{ name: "DEMO Welcome letter", edited: true, forWho: B("Everyone", "Mọi người"), langs: "EN VI",
                snip: B("Welcome to Hoa Sen Retail Co.…", "Chào mừng bạn đến với Hoa Sen Retail Co.…") }]],
        ];
        const sections = groups.map(([label, icon, cards], i) => `
            <section ${i === 0 ? ATTR_DS_GROUP : ""}>
                <h3>${ic(icon)}${esc(tx(label))}${SP}<span class="lrn-sub2">${esc(N(cards.length))}</span></h3>
                <div class="lrn-grid g3">${cards.map(card).join("")}</div>
            </section>`).join("");
        const chips = [[B("All", "Tất cả"), 10], [B("Hiring", "Tuyển dụng"), 1], [B("Joining", "Gia nhập"), 2], [B("Probation period", "Thử việc"), 3],
                       [B("Leaving", "Nghỉ việc"), 2], [B("Certificates", "Giấy xác nhận"), 1], [B("Other", "Khác"), 1]]
            .map(([l, n], i) => `<span class="lrn-chip ${i === 0 ? "b" : ""}">${esc(tx(l))}${SP}<b>${esc(N(n))}</b></span>`).join("");
        return `
            <div class="lrn-zhead" data-coach="ds-hero">
                <div><h3>${ic("file-text")}${esc(tx(B("Documents", "Tài liệu")))}</h3>
                <p class="lrn-note">${esc(tx(B("The wording and the look of every letter Payobook prepares: change it, add details from the person's record, decide who sees which paragraph, and check it with a real person before anything is printed.",
                    "Nội dung và giao diện của mọi lá thư Payobook lập: chỉnh sửa, thêm thông tin từ hồ sơ của người nhận, quyết định ai thấy đoạn nào, và kiểm tra với một người thật trước khi in.")))}</p></div>
                <span class="lrn-push"></span>
                <button class="lrn-btn sm pri">${ic("plus")}${esc(tx(B("New document", "Tài liệu mới")))}</button>
            </div>
            <p class="lrn-note">${ic("sparkles")}<b>${esc(tx(B("Pick a letter to make it yours.", "Chọn một lá thư để biến nó thành của bạn.")))}</b></p>
            <div class="lrn-strip" data-coach="ds-filter">
                <span class="lrn-chip">${ic("search")}${esc(tx(B("Find a document", "Tìm tài liệu")))}${SP}<kbd>/</kbd></span>${chips}
            </div>
            ${sections}
            <button class="lrn-btn sm ghost" ${navAttr("docdesigner")}>${ic("pencil")}${esc(tx(B("Open", "Mở")))}${SP}${esc(d.letter)}</button>
            <div class="lrn-ddtail"></div>`;
    },

    /* ------------------------------ Settings › HR › Documents › the designer
       DOCSTUDIO F (2026-11-26) — the designer for the experience letter: the
       top bar (All documents, the name, Your wording, Make a copy for…,
       Built-in wording, Save), the Fields list with the preview person's
       real values (Monthly pay locked), the language tabs and the
       formatting bar with Show only when…, the page itself (letterhead, a
       field chip, one paragraph only for Indonesia), and on the right the
       Preview tab for Nguyễn Thị Mai (Vietnam: the paragraph is hidden for
       her) with the Page tab drawn open below it. */
    docdesigner() {
        return docDesignerHTML(false);
    },

    /* --------------------------- Settings › HR › Documents › an offer letter
       DOCSTUDIO A1 (2026-11-26) — the same designer on an offer letter:
       "Preview with · An offer" (pb_doc_studio_hiring), the offer's own
       fields with the pay lines table, the candidate's signature line under
       the company's; then the Hiring offer panel's language choice beside
       Which letter (offer_board.xml). Anchors dh-* are the product's own. */
    offerletters() {
        return docDesignerHTML(true);
    },

    /* --------------------- People › Employees › Contract › Contract document
       DOCSTUDIO A2 (2026-11-26) — the contract panel's action row with the
       Contract document button (pb_doc_contracts), and the sheet it opens:
       the head (the document, the person, the contract's reference, the
       Vietnam copy's note, the language switch), the amber Sample wording
       line, what needs attention, the actions, the saved versions and the
       finished contract on paper — two languages side by side. Anchors dc-*
       are the product's own (contract_doc.xml). */
    contractdocs() {
        const c = PRACTICE.contractdocs;
        return `
            <div class="lrn-panel">
                <span class="lrn-sub2">${esc(EMP.mai.name)}${DOT}${esc(c.ref)}</span>
                <div class="lrn-strip"><b>${esc(tx(B("Next step", "Bước tiếp theo")))}</b>
                    <button class="lrn-btn sm ghost">${esc(tx(B("Renew", "Gia hạn")))}</button>
                    <button class="lrn-btn sm pri" data-coach="dc-button">${ic("file-text")}${esc(tx(B("Contract document", "Văn bản hợp đồng")))}</button></div>
            </div>
            <div class="lrn-panel lrn-zdrawer">
                <div class="lrn-zhead" data-coach="dc-head">
                    <div><h3>${ic("file-signature")}${esc(tx(B("Employment contract — Vietnam", "Hợp đồng lao động — Việt Nam")))}</h3>
                    <span class="lrn-sub2">${esc(EMP.mai.name)}${DOT}${esc(c.ref)}${DOT}${ic("globe")}${esc(tx(B("Using the wording for Vietnam", "Dùng nội dung dành cho Việt Nam")))}</span></div>
                    <span class="lrn-push"></span>
                    <span class="lrn-chip">${ic("globe")}${esc(tx(B("Tiếng Việt · English", "Tiếng Việt · English")))}</span>
                    <button class="lrn-btn sm ghost" aria-label="${esc(tx(B("Close", "Đóng")))}">${ic("x")}</button>
                </div>
                <div class="lrn-ddnote" data-coach="dc-sample">${ic("alert-triangle")}<b>${esc(tx(B("Sample wording.", "Nội dung mẫu.")))}</b>${SP}${
                    esc(tx(B("Have your own lawyer check it before you use it.", "Hãy nhờ luật sư của bạn kiểm tra trước khi sử dụng.")))}
                    <span class="lrn-chip">${esc(tx(B("Not printed", "Không in ra")))}</span>
                    <button class="lrn-btn sm ghost">${ic("pencil")}${esc(tx(B("Make it yours", "Sửa thành nội dung của bạn")))}</button></div>
                <div class="lrn-dd2">
                    <aside class="lrn-ddside">
                        <div class="lrn-panel" data-coach="dc-missing">
                            <b>${ic("alert-triangle")}${esc(tx(B("1 thing is missing", "Còn thiếu 1 thông tin")))}</b>
                            <p class="lrn-note">${esc(tx(B("These print as nothing. Press one to fill it in.", "Những mục này sẽ in ra trống. Bấm vào một mục để điền.")))}</p>
                            <span class="lrn-ddamber">${ic("user")}${esc(tx(B("No ID number", "Chưa có số giấy tờ tùy thân")))}</span>
                        </div>
                        <div class="lrn-ddside" data-coach="dc-acts">
                            <button class="lrn-btn sm pri">${ic("download")}${esc(tx(B("Download PDF", "Tải PDF")))}${SP}<kbd>⌘P</kbd></button>
                            <button class="lrn-btn sm">${ic("save")}${esc(tx(B("Save to documents · v2", "Lưu vào tài liệu · v2")))}${SP}<kbd>⌘S</kbd></button>
                            <button class="lrn-btn sm ghost">${ic("pencil")}${esc(tx(B("Change the wording", "Sửa nội dung")))}</button>
                        </div>
                        <div class="lrn-panel" data-coach="dc-versions">
                            <b>${ic("history")}${esc(tx(B("Saved versions", "Các phiên bản đã lưu")))}</b>
                            <div class="lrn-kv2"><span><b>v1</b>${SP}${esc(c.saved)}</span>${ic("download")}</div>
                        </div>
                    </aside>
                    <div data-coach="dc-paper">
                        <div class="lrn-ddpaper">
                            <div class="lrn-ddlh">${ic("home")}<span><b>Hoa Sen Retail Co.</b><br>${esc(tx(B("Hà Nội, Vietnam", "Hà Nội, Việt Nam")))}</span></div>
                            <div class="lrn-ddcols"><div><b>HỢP ĐỒNG LAO ĐỘNG</b><br>Người lao động:${SP}${esc(EMP.mai.name)}</div>
                                <div><b>EMPLOYMENT CONTRACT</b><br>The employee:${SP}${esc(EMP.mai.name)}</div></div>
                            <div class="lrn-ddcols"><div>Thời hạn: từ 01/01/2026 đến 31/12/2026.</div>
                                <div>Term: from 01/01/2026 to 31/12/2026.</div></div>
                            <div class="lrn-ddcols"><div>Thử việc đến 28/02/2026.</div>
                                <div>Probation period until 28/02/2026.</div></div>
                        </div>
                    </div>
                </div>
            </div>`;
    },

    /* ------------------------------------- Compliance › Generate a filing
       The flow a Filings tile opens: Choose the filing → Scope → Generate. */
    filing_flow() {
        const g = PRACTICE.govreports;
        const steps = [B("Choose the filing", "Chọn hồ sơ"), B("Scope", "Phạm vi"), B("Generate", "Tạo")]
            .map((x, i) => `<div class="lrn-zrailrow ${i === 0 ? "done" : i === 1 ? "cur" : ""}">
                <span class="lrn-wdot">${i === 0 ? ic("check") : i + 1}</span><span><b>${esc(tx(x))}</b></span></div>`).join("");
        const first = g.groups[0].reports[0];
        return `
            <div class="lrn-zbp lrn-y2col">
                <nav class="lrn-zbprail" data-coach="cp-gen-steps">
                    <span class="lrn-zeyebrow">${esc(tx(B("Generate a filing", "Tạo hồ sơ")))}</span>${steps}</nav>
                <div class="lrn-panel" data-coach="cp-generate">
                    <div class="lrn-kv2"><span>${esc(tx(B("Filing", "Hồ sơ")))}</span><b>${esc(first.en)}${SP}·${SP}${esc(first.vi)}</b></div>
                    <div class="lrn-kv2"><span>${esc(tx(B("Company", "Công ty")))}</span><b>Hoa Sen Retail Co.</b></div>
                    <div class="lrn-kv2"><span>${esc(tx(B("Month", "Tháng")))}</span><b>${esc(tx(g.period))}</b></div>
                    <div class="lrn-strip">
                        <button class="lrn-btn sm ghost">${esc(tx(B("Back", "Quay lại")))}</button>
                        <button class="lrn-btn sm pri" data-coach="cp-gen-go">${esc(tx(B("Generate", "Tạo")))}</button>
                    </div>
                    <p class="lrn-note">${esc(tx(B("Generating makes the files for you to download. Nothing is sent anywhere.",
                        "Tạo hồ sơ chỉ sinh ra các tệp để bạn tải xuống. Không có gì được gửi đi đâu cả.")))}</p>
                </div>
            </div>`;
    },

    /* ------------------------------ Compliance › Bank, Young workers, Audit */
    compliancemore() {
        const c = PRACTICE.compliance;
        const bank = c.bank.map(([k, v], i) => `${i ? `<span class="lrn-rline"></span>` : ""}<span class="lrn-ystage"><b>${esc(N(v))}</b>${esc(tx(k))}</span>`).join("");
        const young = c.young.map(([k, v]) => kpiTile("shield-check", "", N(v), k)).join("");
        const audit = c.audit.map(([k, v]) => kpiTile("eye", "", N(v), k)).join("");
        return `
            <div class="lrn-panel" data-coach="cp-bank">
                <h3>${ic("landmark")}${esc(tx(B("Bank", "Ngân hàng")))}</h3>
                <div class="lrn-ystages" data-coach="cp-bank-steps">${bank}</div>
                <div class="lrn-panel lrn-zdrop" data-coach="cp-bank-new">
                    <h3>${ic("upload")}${esc(tx(B("New bank-change request", "Yêu cầu thay đổi ngân hàng mới")))}</h3>
                    <p class="lrn-note">${esc(tx(B("Drop a bank confirmation letter, statement or passbook.",
                        "Thả thư xác nhận của ngân hàng, sao kê hoặc sổ tiết kiệm vào đây.")))}</p>
                </div>
            </div>
            <div class="lrn-grid g2 top">
                <div class="lrn-panel" data-coach="cp-young"><h3>${ic("shield-check")}${esc(tx(B("Young workers", "Lao động chưa thành niên")))}</h3>
                    <div class="lrn-grid g4">${young}</div></div>
                <div class="lrn-panel" data-coach="cp-audit"><h3>${ic("eye")}${esc(tx(B("Audit", "Nhật ký kiểm toán")))}</h3>
                    <div class="lrn-grid g4">${audit}</div>
                    <div class="lrn-strip" data-coach="cp-audit-filters">${[B("Today", "Hôm nay"), B("This week", "Tuần này"),
                        B("By me", "Do tôi"), B("Salary only", "Chỉ có lương"), B("Logins", "Đăng nhập")].map((f, i) =>
                        `<button class="lrn-chip ${i === 3 ? "b" : ""}">${esc(tx(f))}</button>`).join("")}</div></div>
            </div>`;
    },

    /* ------------------------------- Home › Wall and the rest of People */
    peoplemore() {
        const m = PRACTICE.more;
        const tiles = m.tiles.map(([k, v]) => `<div class="lrn-ztile"><b>${esc(tx(k))}</b><span class="lrn-sub2">${esc(tx(v))}</span></div>`).join("");
        return `
            <div class="lrn-panel" data-coach="rep-pm-wall">
                <h3>${ic("heart")}${esc(tx(B("What people said about each other", "Mọi người nói gì về nhau")))}</h3>
                <div class="lrn-yrole">
                    <b>${esc(m.praise.from)}${SP}${ic("arrow-right")}${SP}${esc(m.praise.to)}</b>
                    <span class="lrn-sub2">${esc(tx(m.praise.text))}</span>
                    <span class="lrn-chip ok">${esc(tx(m.praise.value))}</span>
                </div>
                <button class="lrn-btn sm pri">${ic("heart")}${esc(tx(B("Say thank you", "Nói lời cảm ơn")))}</button>
            </div>
            <div class="lrn-grid g2 top">
                <div class="lrn-panel" data-coach="rep-pm-announce">
                    <h3>${ic("message-circle")}${esc(tx(B("Home › Announce", "Trang chủ › Thông báo")))}</h3>
                    <div class="lrn-yrole"><b>${esc(tx(m.announce.title))}</b><span class="lrn-sub2">${esc(tx(m.announce.when))}</span></div>
                </div>
                <div class="lrn-panel" data-coach="rep-pm-plan">
                    <h3>${ic("calendar")}${esc(tx(B("Home › Announce › Calendar", "Trang chủ › Thông báo › Lịch")))}</h3>
                    <span class="lrn-sub2">${esc(tx(B("The month's messages on one calendar, planned by the people who send them.",
                        "Các thông báo của tháng trên một lịch, do những người gửi lên kế hoạch.")))}</span>
                </div>
            </div>
            <div class="lrn-ztiles" data-coach="rep-pm-tiles">${tiles}</div>`;
    },

    /* ------------------------------------------ People › Pay › Bands
       One family, three bands, everybody placed. The picture is a range per
       band with a dot per person; a dot outside its range says so. */
    paybands() {
        const b = PRACTICE.paybands;
        const lo = Math.min(...b.bands.map((x) => x.min)) * 0.92;
        const hi = Math.max(...b.bands.map((x) => x.max)) * 1.04;
        const at = (v) => Math.round((v - lo) / (hi - lo) * 1000) / 10;
        const rows = b.bands.map((band) => {
            const below = band.people.filter((x) => x.pay < band.min).length;
            const dots = band.people.map((x) => `<i class="lrn-ydot ${x.pay < band.min ? "out" : ""}" style="left:${at(x.pay)}%"
                title="${esc(x.name + DOT + M(x.pay))}"></i>`).join("");
            return `<div class="lrn-yband">
                <span class="lrn-nm">${esc(tx(band.level))}</span>
                <span class="lrn-ytrack"><i class="lrn-yrange" style="left:${at(band.min)}%;width:${at(band.max) - at(band.min)}%"></i>
                    <i class="lrn-ymid" style="left:${at(band.mid)}%"></i>${dots}</span>
                <span>${below ? `<span class="lrn-chip warn">${esc(N(below))}${SP}${esc(tx(B("below", "dưới")))}</span>` : ""}</span>
            </div>`;
        }).join("");
        const health = b.health.map((h) => `<div class="lrn-kv2"><span>${esc(tx(h.k))}</span><b class="${h.tone === "warn" ? "lrn-yw" : ""}">${
            esc(typeof h.v === "number" ? N(h.v) : h.v)}</b></div>`).join("");
        return `
            ${payTabs(0)}
            <div class="lrn-zhead" data-coach="pp-bands-tools">
                <span class="lrn-chip b">${ic("layers")}${esc(tx(b.family))}</span><span class="lrn-push"></span>
                <button class="lrn-btn sm ghost">${ic("rotate-ccw")}${esc(tx(B("Work it out again", "Tính lại")))}</button>
                <button class="lrn-btn sm ghost">${ic("download")}${esc(tx(B("Export", "Xuất ra")))}</button>
                <button class="lrn-btn sm ghost">${ic("upload")}${esc(tx(B("Import", "Nhập vào")))}</button>
                <button class="lrn-btn sm pri">${ic("user-plus")}${esc(tx(B("Place a new hire", "Xếp lương người mới")))}</button>
            </div>
            <div class="lrn-grid g2 top">
                <div class="lrn-panel" data-coach="pp-band-picture">
                    <h3>${ic("bar-chart")}${esc(tx(B("The band picture", "Bức tranh khoảng lương")))}</h3>
                    <div class="lrn-ybands">${rows}</div>
                    <p class="lrn-note">${esc(tx(B("The shaded range is the band; the tick is its middle; each dot is a person.",
                        "Phần tô màu là khoảng lương; vạch là điểm giữa; mỗi chấm là một người.")))}</p>
                </div>
                <div class="lrn-panel" data-coach="pp-health">
                    <h3>${ic("lightbulb")}${esc(tx(B("Worth knowing", "Đáng biết")))}</h3>
                    ${health}
                    <p class="lrn-note">${esc(tx(B("Nothing here changes anybody's pay.", "Không có gì ở đây thay đổi lương của ai.")))}</p>
                </div>
            </div>
            <div class="lrn-panel" data-coach="pp-fairness">
                <h3>${ic("scale")}${esc(tx(B("Fairness", "Công bằng")))}</h3>
                <div class="lrn-kv2"><span>${esc(tx(B("Pay gap by gender", "Chênh lệch lương theo giới")))}${DOT}${esc(tx(B("Across everybody", "Trên toàn bộ nhân sự")))}</span><b>${esc(b.fairness.gap)}</b></div>
                <p class="lrn-note">${esc(tx(B("Worked out when you open it, never stored. Print the statement to keep one.",
                    "Được tính khi bạn mở, không bao giờ được lưu. In bản tường trình nếu muốn giữ lại.")))}</p>
            </div>`;
    },

    /* ------------------------------------------ People › Pay › Review
       The worksheet a learner can press. THE HERO: the budget meter carries
       its before and after (data-from / data-to) so the lesson can fill it
       as the rises go in (visuals.js runMeter). */
    payreview() {
        const r = PRACTICE.payreview;
        const pct = Math.round(r.used / r.budget * 100);
        const stages = r.stages.map((x, i) => `<span class="lrn-ystage ${i === r.at ? "on" : ""}">${esc(tx(x))}</span>`).join(`<span class="lrn-rline"></span>`);
        const band = { line: B("in line with the others", "ngang với những người khác"), out: B("stands out", "nổi bật") };
        const rows = r.rows.map((x) => {
            const rise = r.rise(x);
            const mid = x.emp.base >= 13000000 ? 15000000 : x.emp.base >= 10500000 ? 12500000 : 10000000;
            return `<tr>
                <td><b>${esc(x.emp.name)}</b>${x.below ? `<br><span class="lrn-chip warn">${esc(tx(B("Paid below the band", "Được trả dưới khoảng lương")))}</span>` : ""}</td>
                <td>${esc(N(x.score))}</td>
                <td>${esc(N(Math.round(x.emp.base / mid * 100)))}%</td>
                <td>${esc(M(x.emp.base))}</td>
                <td>${esc(N(x.pct))}%</td>
                <td><b>${esc(M(rise))}</b></td>
                <td>${esc(M(x.emp.base + rise))}</td>
                <td><span class="lrn-chip ${x.mark === "out" ? "warn" : "ok"}">${esc(tx(band[x.mark]))}</span></td>
            </tr>`;
        }).join("");
        const cols = [B("Person", "Người"), B("Score", "Điểm đánh giá"), B("In the band", "Trong khoảng lương"), B("Paid now", "Đang được trả"),
                      B("Rise", "Mức tăng"), B("Rise", "Mức tăng"), B("New pay", "Lương mới"), B("Calibration", "Cân chỉnh")];
        cols[4] = B("Guidance", "Hướng dẫn");
        return `
            ${payTabs(2)}
            <div class="lrn-zhead" data-coach="pp-reviews">
                <h3>${ic("trending-up")}${esc(tx(r.name))}</h3><span class="lrn-push"></span>
                <button class="lrn-btn sm ghost">${esc(tx(B("Set up guidance", "Thiết lập hướng dẫn")))}</button>
                <button class="lrn-btn sm">${ic("plus")}${esc(tx(B("New review", "Đợt xét lương mới")))}</button>
            </div>
            <div class="lrn-ystages" data-coach="pp-stepper">${stages}</div>
            <div class="lrn-grid g3" data-coach="pp-meters">
                <div class="lrn-kpi" data-coach="rep-pr-budget">
                    <div class="lrn-kt">${ic("banknote")}<span>${esc(tx(B("Budget", "Ngân sách")))}</span></div>
                    <div class="lrn-kv"><span data-meternum="1" data-from="0" data-to="${r.used}" data-cap="${r.budget}">${esc(M(r.used))}</span></div>
                    <div class="lrn-ymeter"><i data-meterfill="1" style="width:${pct}%"></i></div>
                    <div class="lrn-ksub">${esc(tx(B("of", "trên")))}${SP}${esc(M(r.budget))}${DOT}${esc(N(r.budgetPct))}%${SP}${esc(tx(B("of the wage bill", "quỹ lương")))}</div>
                </div>
                ${kpiTile("scale", "", "0", B("Fairness", "Công bằng"))}
                ${kpiTile("star", "", N(r.rows.length) + " / " + N(r.rows.length), B("Scores", "Điểm đánh giá"))}
            </div>
            <div class="lrn-ywf">
                <div class="lrn-panel lrn-ywfmain" data-coach="pp-worksheet">
                    <!-- FILTER wave 8 (2026-10-31): the six filters are the
                         first views of the shared filter panel, then the
                         Filters button and the search. -->
                    <div class="lrn-strip" data-coach="pp-filters">${[B("Everybody", "Tất cả mọi người"), B("My team", "Nhóm của tôi"), B("Not scored", "Chưa chấm điểm"),
                        B("Stops approval", "Chặn duyệt"), B("Paid below the band", "Được trả dưới khoảng lương"), B("No rise", "Không tăng")]
                        .map((f, i) => `<span class="lrn-chip ${i === 0 ? "b" : ""}">${esc(tx(f))}</span>`).join("")}
                        <span class="lrn-chip">${ic("sliders")}${esc(tx(B("Filters", "Bộ lọc")))}</span>
                        <span class="lrn-chip">${ic("search")}${esc(tx(B("Find a person, a job or a team", "Tìm một người, một công việc hoặc một nhóm")))}</span></div>
                    <div class="lrn-ztablewrap"><table class="lrn-ztable">
                        <thead><tr>${cols.map((c) => `<th>${esc(tx(c))}</th>`).join("")}</tr></thead>
                        <tbody>${rows}</tbody>
                    </table></div>
                </div>
                <aside class="lrn-panel lrn-ydock">
                    <div class="lrn-ytools" data-coach="pp-bulk">
                        <button class="lrn-btn sm pri" ${ATTR_PR_GUIDE}>${esc(tx(B("Use the guidance", "Dùng hướng dẫn")))}</button>
                        <button class="lrn-btn sm ghost">${esc(tx(B("Add 1%", "Thêm 1%")))}</button>
                        <button class="lrn-btn sm ghost">${esc(tx(B("Take off 1%", "Bớt 1%")))}</button>
                        <button class="lrn-btn sm ghost">${esc(tx(B("Share out what is left", "Chia phần còn lại")))}</button>
                        <button class="lrn-btn sm" ${ATTR_PR_CAL}>${ic("scale")}${esc(tx(B("Calibration", "Cân chỉnh")))}</button>
                    </div>
                    <div class="lrn-yclean" data-coach="pp-calibration">
                        <b>${esc(tx(B("Worth a second look", "Đáng xem lại")))}</b>
                        <p class="lrn-note">${esc(EMP.trang.name)}${DOT}${esc(tx(B("top score, smallest rise — stands out", "điểm cao nhất, mức tăng nhỏ nhất — nổi bật")))}</p>
                    </div>
                    <div class="lrn-yclean" data-coach="pp-stops">
                        <b>${esc(tx(B("What stops approval", "Điều gì chặn duyệt")))}</b>
                        <p class="lrn-note">${esc(tx(B("Nothing. Within the budget, everybody scored, no limit broken.",
                            "Không có gì. Trong ngân sách, mọi người đã được chấm điểm, không vượt giới hạn nào.")))}</p>
                    </div>
                    <div class="lrn-strip" data-coach="pp-review-actions">
                        <button class="lrn-btn sm pri" ${ATTR_PR_SEND}>${ic("send")}${esc(tx(B("Send for approval", "Gửi duyệt")))}</button>
                    </div>
                </aside>
            </div>`;
    },

    /* ------------------------------------------------- People › Plan */
    decisionroom() {
        const d = PRACTICE.decisionroom;
        const presets = d.presets.map((x) => `<button class="lrn-btn sm ghost">${esc(tx(x))}</button>`).join("");
        const levers = d.levers.map(([k, v]) => `<div class="lrn-kv2"><span>${esc(tx(k))}</span><b>${esc(v)}</b></div>`).join("");
        const tabs = d.results.map((x, i) => `<button class="lrn-lens ${i === 1 ? "on" : ""}">${esc(tx(x))}</button>`).join("");
        const diff = Math.abs(d.exact - d.estimate) / d.estimate * 100;
        const exact = tx(B("Exact cost", "Chi phí chính xác")) + SP + M(d.exact) + DOT + tx(B("the estimate was", "ước tính là"))
            + SP + M(d.estimate) + SP + "(±" + P(Math.round(diff * 10) / 10) + ")";
        return `
            <div class="lrn-zhead" data-coach="dr-head">
                <div><span class="lrn-zeyebrow">${esc(tx(B("Decision Room", "Phòng quyết định")))}</span>
                    <h3>${esc(tx(B("See the year before you commit to it.", "Nhìn thấy cả năm trước khi bạn cam kết.")))}</h3></div>
                <span class="lrn-push"></span>
                <button class="lrn-btn sm ghost">${ic("undo")}${esc(tx(B("Undo", "Hoàn tác")))}</button>
                <button class="lrn-btn sm ghost">${esc(tx(B("Reset", "Đặt lại")))}</button>
                <button class="lrn-btn sm pri">${esc(tx(B("Save plan", "Lưu kế hoạch")))}</button>
            </div>
            <div class="lrn-ywf">
                <div class="lrn-panel lrn-ywfmain" data-coach="dr-levers">
                    <span class="lrn-zeyebrow">${esc(tx(B("What if we…", "Nếu chúng ta…")))}</span>
                    <div class="lrn-strip" data-coach="dr-presets">${presets}</div>
                    ${levers}
                    <p class="lrn-note">${esc(tx(B("Explore freely. Nothing here changes payroll.", "Cứ thoải mái khám phá. Không có gì ở đây thay đổi bảng lương.")))}</p>
                </div>
                <aside class="lrn-panel lrn-ydock" data-coach="dr-goals">
                    <h3>${ic("target")}${esc(tx(B("Your definition of a good year", "Định nghĩa của bạn về một năm tốt")))}</h3>
                    <p class="lrn-note">${esc(tx(B("Six goals. The room keeps score.", "Sáu mục tiêu. Căn phòng tự chấm điểm.")))}</p>
                </aside>
            </div>
            <div class="lrn-zmodes" data-coach="dr-results">${tabs}</div>
            <div class="lrn-panel" data-coach="dr-compare">
                <h3>${ic("git-merge")}${esc(tx(B("Compare possibilities, with confidence.", "So sánh các khả năng, một cách tự tin.")))}</h3>
                <div class="lrn-kv2"><span>${esc(tx(B("Grow thoughtfully", "Tăng trưởng thận trọng")))}</span><b>${esc(M(d.estimate))}</b></div>
                <div class="lrn-strip">
                    <button class="lrn-btn sm" data-coach="dr-exact">${ic("calculator")}${esc(tx(B("Exact cost", "Chi phí chính xác")))}</button>
                    <button class="lrn-btn sm pri" data-coach="dr-propose">${ic("send")}${esc(tx(B("Propose", "Đề xuất")))}</button>
                    <button class="lrn-btn sm ghost" data-coach="dr-brief">${ic("download")}${esc(tx(B("Export the decision brief", "Xuất bản tóm tắt quyết định")))}</button>
                </div>
                <p class="lrn-note" data-coach="rep-dr-exact">${esc(exact)}</p>
            </div>`;
    },

    /* --------------------------------------------- Lifecycle › Hiring
       LEARN REFRESH 2 — the rebuilt board (RECRUIT P1–P8). A role is opened
       in the guided set-up (OPENROLE); its request is a chip on the card; the
       first card opens the role's own page (`hiringrole`), and Open a role
       opens the second view (`hiring_request`, the set-up's step 1). */
    hiring() {
        const h = PRACTICE.hiring;
        const roles = h.roles.map((r, i) => `
            <div class="lrn-yrole ${r.open ? "lrn-ykopen" : ""}" ${i === 0 ? ATTR_HI_CARD + SP + navAttr("hiringrole") : ""}>
                <b>${ic("briefcase")}${esc(tx(r.title))}</b>
                <span class="lrn-sub2">${esc(tx(B("Step", "Bước")))}${SP}${esc(N(r.step))}${esc(tx(B(" of 4", "/4")))}${
                    r.cands ? DOT + esc(N(r.cands)) + SP + esc(tx(B("candidates", "ứng viên"))) : ""}</span>
                <span class="lrn-strip"><span class="lrn-chip ${r.req[1]}" ${i === 0 ? ATTR_HI_REQ : ""}>${esc(tx(r.req[0]))}</span>${
                    r.chips.map((c) => `<span class="lrn-chip">${esc(tx(c))}</span>`).join("")}</span>
                <span class="lrn-ynext" ${i === 0 ? ATTR_HI_NEXT : ""}><b>${esc(tx(B("Next:", "Tiếp theo:")))}</b>${SP}${esc(tx(r.next))}${SP}<span class="lrn-btn sm ghost">${esc(tx(r.btn))}</span></span>
            </div>`).join("");
        return `
            <div class="lrn-zhead">
                <span class="lrn-push"></span>
                <button class="lrn-btn sm ghost" data-coach="hi-tools">${ic("settings")}${esc(tx(B("Hiring tools", "Công cụ tuyển dụng")))}</button>
                <button class="lrn-btn sm ghost" data-coach="hi-setup" ${navAttr("hiringsetup")}>${ic("sliders")}${esc(tx(B("Set up hiring", "Thiết lập tuyển dụng")))}</button>
                <button class="lrn-btn sm ghost" data-coach="hi-ask">${ic("send")}${esc(tx(B("Ask a manager for a request", "Nhờ quản lý gửi đề xuất")))}</button>
                <button class="lrn-btn sm ghost" ${quietAttr(T("careersPage"))}>${esc(T("careersPage"))}</button>
                <button class="lrn-btn sm pri" data-coach="hi-raise" ${navAttr("hiring_request")}>${ic("plus")}${esc(tx(B("Open a role", "Mở một vị trí")))}</button>
            </div>
            ${quietNums(h.numbers, ATTR_HI_NUMS)}
            <div class="lrn-steps" data-coach="hi-steps">${stepButtons(h.steps.map(([l, c], i) => ({ label: l, count: c, on: i === 2 })), B("", ""))}</div>
            <div class="lrn-zmodes" data-coach="hi-tabs"><button class="lrn-lens on">${esc(tx(B("Roles", "Vai trò")))}</button><button class="lrn-lens">${
                esc(tx(B("Interviews", "Phỏng vấn")))}</button><button class="lrn-lens">${esc(tx(B("Resume bank", "Kho hồ sơ")))}</button></div>
            <!-- FILTER W3 (2026-10-31): the shared filter panel on every Hiring
                 list. View tabs, a Filters button that opens the left panel,
                 the search, and the applied filters as chips. -->
            <div class="lrn-strip" data-coach="hi-filters">
                <span class="lrn-chip b">${esc(tx(B("All roles", "Mọi vị trí")))}</span>
                <span class="lrn-chip">${esc(tx(B("Open roles", "Vị trí đang mở")))}</span>
                <span class="lrn-chip">${esc(tx(B("Nobody asked yet", "Chưa nhờ ai")))}</span>
                <span class="lrn-chip">${ic("sliders")}${esc(tx(B("Filters", "Bộ lọc")))}</span>
                <span class="lrn-chip">${ic("search")}${esc(tx(B("Search a role, a department, a recruiter…", "Tìm vị trí, phòng ban, chuyên viên tuyển dụng…")))}</span>
            </div>
            <div class="lrn-yroles" data-coach="hi-row">${roles}</div>
            <details class="lrn-panel">
                <summary>${esc(tx(B("Field examples", "Ví dụ cho từng mục")))}</summary>
                ${[
                    [B("Role status", "Trạng thái vị trí"), B("Being set up means work remains.", "Đang thiết lập nghĩa là còn việc cần làm.")],
                    [B("Hiring request", "Yêu cầu tuyển dụng"), B("Wait for agreement before sending an offer.", "Chờ duyệt rồi mới gửi lời mời.")],
                    [B("Confidential", "Bảo mật"), B("A private search for a manager.", "Tìm quản lý một cách kín đáo.")],
                    [B("No recruiter yet", "Chưa có chuyên viên tuyển dụng"), B("Open Countries to choose An.", "Mở Quốc gia để chọn An.")],
                    [B("Budget", "Ngân sách"), B("Over by 500 means you need 500 more.", "Vượt 500 nghĩa là cần thêm 500.")],
                    [B("Next", "Tiếp theo"), B("Ask the manager for a request.", "Nhờ quản lý làm đề xuất.")],
                ].map(([label, example]) => `<div class="lrn-kv2"><span>${esc(tx(label))}</span><b>${esc(tx(example))}</b></div>`).join("")}
            </details>`;
    },

    /* OPENROLE P7 (2026-12-13) — Open a role is the guided set-up
       (pb_hiring role_studio.xml on the shared guided screen): the rail of
       nine steps in three groups, step 1 "What role are you opening?" with
       Save and continue, and the two side cards. Only step 1 is drawn — the
       other eight are names on the rail, as the lesson says. Save and
       continue is a Try target; it saves nothing here. */
    hiring_request() {
        const st = PRACTICE.hiring.studio;
        const rail = st.rail.map(([group, rows]) => `
            <span class="lrn-zeyebrow lrn-zsetgh">${esc(tx(group))}</span>${rows.map(([title, line, mark]) => `
            <div class="lrn-zrailrow ${mark === "on" ? "cur" : ""}" ${mark === "signoff" ? 'data-coach="rep-hi-signoff"' : ""}>
                <span class="lrn-wdot">${ic(mark === "on" ? "pencil" : "check-circle")}</span>
                <span><b>${esc(tx(title))}</b><br><span class="lrn-sub2">${esc(tx(line))}</span></span>
            </div>`).join("")}`).join("");
        const fields = st.fields.map(([k, v]) => `<div class="lrn-kv2"><span>${esc(tx(k))}</span><b>${esc(tx(v))}</b></div>`).join("");
        const tiles = (list) => list.map(([label, on]) => `<span class="lrn-ztile ${on ? "on" : ""}">${on ? ic("check") : ""}${esc(tx(label))}</span>`).join("");
        const facts = st.facts.map(([k, v]) => `<div class="lrn-kv2"><span>${esc(tx(k))}</span><b>${esc(tx(v))}</b></div>`).join("");
        const checks = st.checks.map((x) => `<div class="lrn-kv2"><span>${ic("clock")}${esc(tx(x))}</span></div>`).join("");
        const next = st.next.map((x) => `<li>${esc(tx(x))}</li>`).join("");
        return `
            <div class="lrn-zhead">
                <span class="lrn-sub2">${st.crumbs.map((c) => esc(tx(c))).join(" › ")}</span>
                <span class="lrn-chip warn">${esc(tx(st.chip))}</span>
                <span class="lrn-push"></span>
                <button class="lrn-btn sm ghost" ${navAttr("hiring")}>${ic("chevron-left")}${esc(tx(st.back))}</button>
            </div>
            <div class="lrn-zbp">
                <nav class="lrn-zbprail lrn-zsetrail" data-coach="rep-hi-rail">${rail}</nav>
                <div class="lrn-zbpmain lrn-panel" data-coach="rep-hi-open">
                    <div class="lrn-zeyebrow">${esc(tx(st.eyebrow))}</div>
                    <h3 class="lrn-zsetq">${esc(tx(st.heading))}</h3>
                    <p class="lrn-note">${esc(tx(st.lead))}</p>
                    ${fields}
                    <span class="lrn-sub2">${esc(tx(st.why))}</span>
                    <div class="lrn-ztiles">${tiles(st.whyTiles)}</div>
                    <span class="lrn-sub2">${esc(tx(st.kind))}</span>
                    <div class="lrn-ztiles">${tiles(st.kindTiles)}</div>
                    <div class="lrn-strip lrn-zfoot">
                        <span class="lrn-push"></span>
                        <span class="lrn-sub2">Ctrl${SP}+${SP}Enter</span>
                        <button class="lrn-btn sm pri" data-coach="rep-hi-openbtn">${esc(tx(st.save))}${ic("arrow-right")}</button>
                    </div>
                </div>
                <aside class="lrn-zpay">
                    <div class="lrn-panel">
                        <div class="lrn-zeyebrow">${esc(tx(st.sofar))}</div>
                        <div><b>${esc(tx(st.fields[0][1]))}</b></div>
                        ${facts}
                        <div class="lrn-zeyebrow">${esc(tx(st.ready))}</div>
                        ${checks}
                    </div>
                    <div class="lrn-panel" data-coach="rep-hi-next">
                        <div class="lrn-zeyebrow">${esc(tx(st.nextTitle))}</div>
                        <ol class="lrn-note">${next}</ol>
                    </div>
                </aside>
            </div>
            <details class="lrn-panel">
                <summary>${esc(tx(B("Field examples", "Ví dụ cho từng mục")))}</summary>
                <div class="lrn-kv2">
                    <span>${esc(tx(B("Step 8 · Where it goes", "Bước 8 · Đăng ở đâu")))}${DOT}${esc(T("careersPage"))}</span>
                    <button class="lrn-btn sm ghost" ${quietAttr(T("careersPage"))}>${esc(T("designPage"))}</button>
                </div>
                ${[
                    [B("Stages", "Giai đoạn"), B("Skip a second interview.", "Bỏ vòng phỏng vấn thứ hai.")],
                    [B("Required", "Bắt buộc"), B("Ask everyone for a phone number.", "Yêu cầu số điện thoại.")],
                    [B("Channels", "Kênh đăng tin"), B("Show the role on the careers page.", "Hiện vị trí trên trang tuyển dụng.")],
                    [B("Role name", "Tên vị trí"), B("Shop assistant", "Nhân viên bán hàng")],
                    [B("Where can this person work?", "Người này có thể làm việc ở đâu?"), B("A writer can work from home anywhere.", "Người viết bài có thể làm từ nhà ở mọi nước.")],
                    [B("Countries where they can work", "Các quốc gia có thể làm việc"), B("Pick both countries where you have shops.", "Chọn cả hai nước có cửa hàng.")],
                    [B("Department", "Phòng ban"), B("Sales", "Kinh doanh")],
                    [B("Which country's team handles this role?", "Nhóm ở quốc gia nào phụ trách vị trí này?"), B("Your home team handles a worldwide search.", "Nhóm trong nước phụ trách tuyển toàn cầu.")],
                    [B("Where they would work", "Nơi làm việc"), B("City centre shop, mornings", "Cửa hàng trung tâm, ca sáng")],
                    [B("How many people", "Bao nhiêu người"), B("Two drivers means two places.", "Hai tài xế là hai chỗ.")],
                    [B("Why is it needed?", "Vì sao cần vị trí này?"), B("Lan is leaving. Choose a replacement.", "Lan sắp nghỉ. Chọn tuyển thay.")],
                    [B("Reports to", "Báo cáo cho"), B("Lan runs the shop.", "Lan quản lý cửa hàng.")],
                    [B("Level", "Cấp bậc"), B("Senior assistant", "Trợ lý cấp cao")],
                    [B("What the person needs to be able to do", "Những việc người này cần làm được"), B("Serve customers and close the till.", "Phục vụ khách và chốt tiền cuối ca.")],
                    [B("Attach a job description file", "Đính kèm tệp mô tả công việc"), B("A PDF listing daily tasks.", "Tệp PDF ghi việc hằng ngày.")],
                    [B("What kind of role is it?", "Đây là loại vị trí nào?"), B("Technical for a developer.", "Chọn kỹ thuật cho lập trình viên.")],
                    [B("Confidential", "Bảo mật"), B("A manager is about to leave.", "Một quản lý sắp nghỉ.")],
                    [B("Who can apply", "Ai có thể ứng tuyển"), B("People already working here.", "Nhân viên hiện tại.")],
                    [B("Wanted by", "Cần trước ngày"), B("Start on 4 January.", "Bắt đầu ngày 4/1.")],
                    [B("Anything else", "Điều khác"), B("Weekend work twice a month.", "Làm cuối tuần hai lần mỗi tháng.")],
                    [B("How is the cost of this role agreed?", "Chi phí của vị trí này được duyệt thế nào?"), B("Ask Lan to give the cost.", "Nhờ Lan cho biết chi phí.")],
                    [B("Hiring manager", "Quản lý tuyển dụng"), B("Lan needs a driver.", "Lan cần tài xế.")],
                    [B("A note for them", "Lời nhắn cho họ"), B("Please check the yearly cost.", "Vui lòng xem lại chi phí cả năm.")],
                    [B("Reminders", "Nhắc nhở"), B("Every three working days.", "Ba ngày làm việc một lần.")],
                    [B("Expected yearly cost", "Chi phí dự kiến mỗi năm"), B("At 2,000 a month, enter 24,000 for a year.", "Mỗi tháng 2.000 thì cả năm là 24.000.")],
                    [B("Currency", "Tiền tệ"), B("Use the currency on your budget.", "Dùng đồng tiền trong ngân sách.")],
                    [B("Needed by", "Cần trước ngày"), B("Fill the job by 20 December.", "Tuyển xong trước 20/12.")],
                    [B("Agreed by", "Người đồng ý"), B("Lan agreed by email.", "Lan đồng ý qua email.")],
                    [B("Agreed on", "Đã đồng ý ngày"), B("Use the date of Lan’s email.", "Dùng ngày Lan gửi email.")],
                    [B("Try a yearly figure", "Thử một con số mỗi năm"), B("Try 24,000 instead of 26,000.", "Thử 24.000 thay cho 26.000.")],
                    [B("Recruiter", "Chuyên viên tuyển dụng"), B("An will contact candidates.", "An sẽ liên hệ ứng viên.")],
                    [B("Recruiter's manager", "Quản lý của chuyên viên tuyển dụng"), B("Minh leads An’s team.", "Minh phụ trách nhóm của An.")],
                    [B("Start from a template", "Bắt đầu từ một mẫu"), B("Use a plan with two interviews.", "Dùng mẫu có hai vòng phỏng vấn.")],
                    [B("This role's stages", "Các giai đoạn của vị trí này"), B("Skip a second interview.", "Bỏ vòng phỏng vấn thứ hai.")],
                    [B("Template name", "Tên mẫu"), B("Shop hiring", "Tuyển nhân viên cửa hàng")],
                    [B("Kind of role", "Loại vị trí"), B("A plan for technical jobs.", "Mẫu cho việc kỹ thuật.")],
                    [B("Who interviews", "Người phỏng vấn"), B("Lan checks customer service.", "Lan kiểm tra kỹ năng phục vụ.")],
                    [B("Add an interviewer", "Thêm người phỏng vấn"), B("Lan and An meet the finalists.", "Lan và An gặp ứng viên vòng cuối.")],
                    [B("What to look for", "Cần tìm hiểu điều gì"), B("Ask how they help an upset customer.", "Hỏi cách giúp khách đang bực.")],
                    [B("Format", "Hình thức"), B("Meet in person at the shop.", "Gặp trực tiếp tại cửa hàng.")],
                    [B("Length", "Thời lượng"), B("Allow 30 minutes for introductions.", "Dành 30 phút làm quen.")],
                    [B("Minutes", "Phút"), B("75 minutes for a practical test.", "75 phút để thực hành.")],
                    [B("Scorecard", "Phiếu đánh giá"), B("Score listening and teamwork.", "Chấm kỹ năng lắng nghe và làm việc nhóm.")],
                    [B("Include an assignment", "Có bài tập"), B("Write a short reply to a customer.", "Viết thư ngắn trả lời khách.")],
                    [B("Attach the assignment brief", "Đính kèm đề bài"), B("A PDF with three questions.", "Tệp PDF có ba câu hỏi.")],
                    [B("Start from a template", "Bắt đầu từ một mẫu"), B("Start with the shop advert.", "Dùng mẫu tuyển nhân viên cửa hàng.")],
                    [B("Title", "Tiêu đề"), B("Weekend shop assistant", "Nhân viên bán hàng cuối tuần")],
                    [B("One-line summary", "Tóm tắt một dòng"), B("Help shoppers on Saturday mornings.", "Hỗ trợ khách vào sáng thứ Bảy.")],
                    [B("The advert", "Tin tuyển dụng"), B("Help customers choose a bicycle.", "Giúp khách chọn xe đạp.")],
                    [B("Comments", "Góp ý"), B("Ask Lan to check working hours.", "Nhờ Lan kiểm tra giờ làm.")],
                    [B("Pick a form", "Chọn một mẫu đơn"), B("Use the short form for shop jobs.", "Dùng đơn ngắn cho cửa hàng.")],
                    [B("The questions", "Các câu hỏi"), B("Make a phone number required.", "Yêu cầu số điện thoại.")],
                    [B("Ready now", "Sẵn sàng ngay"), B("Switch on the careers page.", "Bật trang tuyển dụng.")],
                    [B("After the offer", "Sau lời mời nhận việc"), B("Check who signs the letter.", "Kiểm tra ai ký thư.")],
                    [B("Check and open", "Kiểm tra và mở"), B("Add a missing recruiter.", "Bổ sung người tuyển dụng.")],
                    [B("Reason", "Lý do"), B("The shop will open later.", "Cửa hàng sẽ mở muộn hơn.")],
                ].map(([label, example]) => `<div class="lrn-kv2"><span>${esc(tx(label))}</span><b>${esc(tx(example))}</b></div>`).join("")}
            </details>`;
    },

    /* ------------------------------- Lifecycle › Hiring › one role's page
       hiring_board_p1.xml: the header's chips and actions (Edit the set-up
       opens the guided set-up, OPENROLE P6), the five tabs,
       the quiet numbers, the columns (one per stage this role shows), the
       Closed rail, and the candidate drawer drawn open on Hoa. Below it,
       Nam after his signature — the Post-offer countdown. */
    hiringrole() {
        const r = PRACTICE.hiringrole;
        const chips = r.chips.map(([l, t]) => `<span class="lrn-chip ${t}">${esc(tx(l))}</span>`).join("");
        const tabs = r.tabs.map((t, i) => `<button class="lrn-lens ${i === 0 ? "on" : ""}">${esc(tx(t))}</button>`).join("");
        const card = (c) => `
            <div class="lrn-ykcard ${c.edge || ""}${SP}${c.open ? "on" : ""}" ${c.open ? ATTR_HB_CARD : ""}>
                <b>${esc(c.name)}</b><span class="lrn-sub2">${esc(tx(c.sub))}</span>
                ${c.shared ? `<span class="lrn-sub2">${ic("lock")}${esc(tx(c.shared))}</span>` : ""}
                ${c.joining ? `<span class="lrn-ymeter"><i style="width:${Math.round(100 * c.joining[0] / c.joining[1])}%"></i></span>` : ""}
            </div>`;
        const cols = r.columns.map((col) => `
            <div class="lrn-ykcol">
                <div class="lrn-ykhead"><span>${esc(tx(col.name))}</span><b>${esc(N(col.cards.length))}</b></div>
                ${col.cards.map(card).join("") || `<span class="lrn-ykempty">—</span>`}
            </div>`).join("");
        const closed = r.closed.map(([l, n]) => `<div class="lrn-kv2"><span>${esc(tx(l))}</span><b>${esc(N(n))}</b></div>`).join("");
        const d = r.drawer;
        const kv = d.kv.map(([k, v]) => `<div class="lrn-kv2"><span>${esc(tx(k))}</span><b>${esc(tx(v))}</b></div>`).join("");
        const scores = d.scores.map(([n, v]) => `<div class="lrn-kv2"><span>${esc(n)}</span><b>${esc(tx(v))}</b></div>`).join("");
        const acts = d.acts.map((a, i) => `<button class="lrn-btn sm ${i === 0 ? "pri" : "ghost"}">${esc(tx(a))}</button>`).join("");
        const j = r.joining;
        const list = j.list.map(([l, done]) => `<div class="lrn-kv2"><span>${done ? ic("check") : ic("clock")}${esc(tx(l))}</span></div>`).join("");
        return `
            <div class="lrn-zhead" data-coach="hb-head">
                <button class="lrn-btn sm ghost" ${navAttr("hiring")}>${ic("chevron-left")}${esc(tx(B("All roles", "Mọi vị trí")))}</button>
                <div><h3>${esc(tx(r.title))}</h3><span class="lrn-strip">${chips}</span></div>
                <span class="lrn-push"></span>
                <button class="lrn-btn sm ghost" data-coach="hb-compare">${esc(tx(B("Compare finalists", "So sánh ứng viên cuối")))}</button>
                <button class="lrn-btn sm ghost" data-coach="hb-editsetup" ${navAttr("hiring_request")}>${ic("pencil")}${esc(tx(B("Edit the set-up", "Sửa phần thiết lập")))}</button>
                <button class="lrn-btn sm ghost">${ic("user-plus")}${esc(tx(B("Add a candidate", "Thêm ứng viên")))}</button>
                <button class="lrn-btn sm pri" data-coach="hb-publish">${ic("send")}${esc(tx(B("Publish to…", "Đăng lên…")))}</button>
            </div>
            <div class="lrn-zmodes" data-coach="hb-tabs">${tabs}</div>
            ${quietNums(r.numbers, ATTR_HB_NUMS)}
            <div class="lrn-ywf">
                <div class="lrn-ywfmain">
                    <div class="lrn-ykan" data-coach="hb-board">${cols}
                        <div class="lrn-ykcol lrn-ykrail" data-coach="hb-closed">
                            <div class="lrn-ykhead"><span>${esc(tx(B("Closed", "Đã đóng")))}</span><b>${esc(N(r.closed.reduce((a, c) => a + c[1], 0)))}</b></div>
                            ${closed}
                            <p class="lrn-note">${esc(tx(r.closedHint))}</p>
                        </div>
                    </div>
                    <div class="lrn-panel" data-coach="hb-joining">
                        <h3>${ic("hourglass")}${esc(j.name)}${DOT}${esc(tx(B("Joining", "Vào làm")))}${SP}${esc(j.date)}</h3>
                        <span class="lrn-sub2">${esc(tx(B("Before they join", "Trước khi vào làm")))}</span>
                        ${list}
                        <p class="lrn-note">${esc(tx(j.note))}</p>
                        <div class="lrn-strip">
                            <button class="lrn-btn sm pri" data-coach="rep-hb-confirm">${ic("check")}${esc(tx(j.confirm))}</button>
                            <button class="lrn-btn sm ghost">${esc(tx(j.change))}</button>
                        </div>
                    </div>
                </div>
                <aside class="lrn-panel lrn-ydock" data-coach="hb-drawer">
                    <h3>${esc(d.name)}</h3>
                    <span class="lrn-sub2">${esc(tx(r.title))}${DOT}<b>${esc(tx(d.stage))}</b></span>
                    ${kv}
                    <div class="lrn-ylocked" data-coach="hb-share">${ic("users")}<span>${esc(tx(d.share))}</span></div>
                    <div class="lrn-yclean" data-coach="hb-cnext">
                        <b>${esc(tx(B("Next", "Tiếp theo")))}</b>
                        <p class="lrn-note">${esc(tx(d.next))}</p>
                        <button class="lrn-btn sm pri">${esc(tx(d.nextBtn))}</button>
                    </div>
                    <b data-coach="rep-hb-scores">${esc(tx(B("Discussion 1", "Trao đổi 1")))}${DOT}${esc(tx(B("Decision", "Quyết định")))}</b>${scores}
                    <span class="lrn-sub2">${ic("lock")}${esc(tx(d.notes))}</span>
                    <div class="lrn-strip" data-coach="hb-cacts">${acts}</div>
                </aside>
            </div>
            <details class="lrn-panel">
                <summary>${esc(tx(B("Field examples", "Ví dụ cho từng mục")))}</summary>
                <div class="lrn-kv2">
                    <span>${esc(tx(B("Publish to…", "Đăng lên…")))}${DOT}${esc(T("careersPage"))}</span>
                    <button class="lrn-btn sm ghost" ${quietAttr(T("careersPage"))}>${esc(T("designCareersPage"))}</button>
                </div>
                ${[
                    [B("Numbers at a glance", "Số liệu tổng quan"), B("Show only people waiting for an interview.", "Chỉ hiện người đang chờ phỏng vấn.")],
                    [B("First look", "Xem lần đầu"), B("First look means nobody has reviewed the application yet.", "Xem lần đầu nghĩa là chưa ai xem xét đơn.")],
                    [B("Department", "Phòng ban"), B("Sales needs a shop assistant.", "Nhóm kinh doanh cần nhân viên bán hàng.")],
                    [B("How many people", "Bao nhiêu người"), B("Two drivers.", "Hai tài xế.")],
                    [B("Confidential", "Bảo mật"), B("A manager is leaving.", "Một quản lý sắp nghỉ.")],
                    [B("Recruiter", "Chuyên viên tuyển dụng"), B("Lan arranges interviews.", "Lan xếp lịch phỏng vấn.")],
                    [B("Hiring request", "Yêu cầu tuyển dụng"), B("Lan agreed the yearly cost on Monday.", "Lan duyệt chi phí năm vào thứ Hai.")],
                    [B("Candidate", "Ứng viên"), B("Two people share a name. Check the email address.", "Hai người trùng tên. Hãy kiểm tra email.")],
                    [B("The job title on the letter", "Chức danh ghi trong thư"), B("Shop assistant", "Nhân viên bán hàng")],
                    [B("Where they will be based", "Nơi làm việc"), B("City centre shop", "Cửa hàng trung tâm")],
                    [B("Who they will report to", "Họ sẽ báo cáo cho ai"), B("Lan runs the shop.", "Lan quản lý cửa hàng.")],
                    [B("Starting on", "Bắt đầu từ"), B("They start on 4 January.", "Bắt đầu ngày 4/1.")],
                    [B("Role country", "Quốc gia làm việc"), B("The recruiting team works abroad.", "Nhóm tuyển dụng ở nước ngoài.")],
                    [B("Country that employs them", "Quốc gia tuyển dụng người này"), B("A remote worker is hired where they live.", "Người làm từ xa được thuê tại nơi họ sống.")],
                    [B("Salary currency", "Đồng tiền trả lương"), B("Use the currency agreed with Lan.", "Dùng đồng tiền đã thỏa thuận với Lan.")],
                    [B("A month of this", "Giá trị mỗi tháng"), B("Pay plus a travel allowance.", "Lương và phụ cấp đi lại.")],
                    [B("A year of this", "Giá trị cả năm"), B("Monthly pay counts twelve times.", "Lương tháng được tính mười hai lần.")],
                    [B("Background check", "Kiểm tra lý lịch"), B("A reference is still missing.", "Còn thiếu thư giới thiệu.")],
                    [B("Document request", "Yêu cầu giấy tờ"), B("Proof of study.", "Giấy xác nhận học tập.")],
                    [B("What is being offered", "Nội dung đề nghị"), B("A monthly travel allowance.", "Phụ cấp đi lại hàng tháng.")],
                    [B("Which letter", "Thư nào"), B("A full-time job letter.", "Thư mời làm toàn thời gian.")],
                    [B("Letter language", "Ngôn ngữ của thư"), B("Choose Vietnamese for Lan.", "Chọn tiếng Việt cho Lan.")],
                    [B("The letter as a PDF", "Thư ở dạng PDF"), B("Check the start date.", "Kiểm tra ngày bắt đầu.")],
                    [B("Sent on", "Ngày gửi"), B("Sent on Monday.", "Gửi thứ Hai.")],
                    [B("What they said", "Họ đã nói gì"), B("They accepted. Ask for the signed copy.", "Họ đã nhận lời. Hãy xin bản đã ký.")],
                    [B("They answered on", "Ngày trả lời"), B("They replied yesterday.", "Họ trả lời hôm qua.")],
                    [B("Signed on", "Ngày ký"), B("Signed Monday, received Friday. Use Monday.", "Ký thứ Hai, nhận thứ Sáu. Chọn thứ Hai.")],
                    [B("Recorded by", "Người ghi nhận"), B("Lan added the file.", "Lan thêm tệp.")],
                    [B("The signed copy", "Bản đã ký"), B("Both people signed the last page.", "Cả hai ký ở trang cuối.")],
                    [B("Country calculation", "Cách tính theo quốc gia"), B("Include the company pension payment.", "Tính cả phần hưu trí công ty đóng.")],
                    [B("Payroll inputs", "Dữ liệu đầu vào lương"), B("Enter the monthly allowance.", "Nhập phụ cấp tháng.")],
                    [B("Calculated on", "Ngày tính"), B("Yesterday, before a pay increase.", "Hôm qua, trước khi tăng lương.")],
                    [B("Employer-cost estimate", "Chi phí dự kiến của công ty"), B("Salary plus employer contributions.", "Lương và phần công ty đóng.")],
                    [B("Candidate signer", "Ứng viên ký"), B("Use the email on their application.", "Dùng email trên đơn ứng tuyển.")],
                    [B("Company counter-signatory", "Người ký đại diện công ty"), B("The head of the department.", "Trưởng phòng.")],
                    [B("I checked the recipients and signature fields", "Tôi đã kiểm tra người nhận và vị trí ký"), B("Check both signature boxes.", "Kiểm tra cả hai ô ký.")],
                    [B("Signing envelope", "Bộ hồ sơ cần ký"), B("A letter and an agreement.", "Thư và hợp đồng.")],
                    [B("Signing status", "Trạng thái ký"), B("Waiting for the company to sign.", "Đang chờ công ty ký.")],
                    [B("Signing update", "Cập nhật chữ ký"), B("Correct an email address.", "Sửa địa chỉ email.")],
                    [B("Last signing check", "Lần kiểm tra chữ ký gần nhất"), B("Last checked yesterday.", "Kiểm tra lần cuối hôm qua.")],
                    [B("Job description", "Mô tả công việc"), B("A newer draft may still be waiting.", "Có thể còn bản nháp mới hơn.")],
                    [B("Hiring request", "Yêu cầu tuyển dụng"), B("Lan still needs to confirm the cost.", "Lan vẫn cần xác nhận chi phí.")],
                    [B("The advert", "Tin tuyển dụng"), B("Correct the opening hours.", "Sửa giờ mở cửa.")],
                    [B("Offers", "Lời mời"), B("Ask for missing papers.", "Yêu cầu giấy tờ còn thiếu.")],
                    [B("Applications", "Đơn ứng tuyển"), B("Keep Lan’s latest application and put the duplicate away.", "Giữ hồ sơ mới của Lan và cất bản trùng.")],
                    [B("Emails", "Email"), B("Open a failed email to check why.", "Mở thư gửi lỗi để xem lý do.")],
                    [B("CV profile", "Hồ sơ CV"), B("Compare the last job title.", "Đối chiếu chức danh gần nhất.")],
                    [B("Shared with", "Đã chia sẻ với"), B("Share the CV with Lan.", "Chia sẻ hồ sơ với Lan.")],
                    [B("Next", "Tiếp theo"), B("Arrange the first interview.", "Xếp lịch phỏng vấn lần đầu.")],
                    [B("Answers", "Câu trả lời"), B("Check when they can start.", "Xem khi nào họ có thể bắt đầu.")],
                    [B("Other first-look answers", "Các lựa chọn xem lần đầu khác"), B("Keep the person in mind for future jobs.", "Cân nhắc người này cho lần tuyển sau.")],
                    [B("Scorecards", "Phiếu đánh giá"), B("Check where two interviewers disagree.", "Xem hai người chấm khác nhau ở đâu.")],
                    [B("Recruiter notes", "Ghi chú của chuyên viên tuyển dụng"), B("Call again on Friday.", "Gọi lại thứ Sáu.")],
                    [B("Timeline", "Dòng thời gian"), B("An moved Lan to interview yesterday.", "Hôm qua An chuyển Lan sang phỏng vấn.")],
                    [B("Documents", "Tài liệu"), B("Read the attached CV.", "Đọc hồ sơ đính kèm.")],
                    [B("Country that employs them", "Quốc gia tuyển dụng người này"), B("The employing country may differ from the hiring team’s country.", "Nước thuê có thể khác nước phụ trách tuyển.")],
                    [B("Salary currency", "Đồng tiền trả lương"), B("Use the currency agreed with Lan.", "Dùng đồng tiền đã thỏa thuận với Lan.")],
                    [B("Which letter…", "Thư nào…"), B("Use the full-time letter.", "Dùng thư cho việc toàn thời gian.")],
                    [B("The signed letter", "Thư đã ký"), B("A signed PDF.", "Tệp PDF đã ký.")],
                    [B("What it is", "Nội dung"), B("An employment agreement.", "Hợp đồng lao động.")],
                    [B("Signed on", "Ngày ký"), B("Signed on Monday, received on Friday. Choose Monday.", "Ký thứ Hai, nhận thứ Sáu. Chọn thứ Hai.")],
                    [B("What it is", "Nội dung"), B("Basic pay", "Lương cơ bản")],
                    [B("Kind", "Loại"), B("A travel allowance.", "Phụ cấp đi lại.")],
                    [B("How often", "Tần suất"), B("A monthly payment counts twelve times a year.", "Khoản hàng tháng tính mười hai lần mỗi năm.")],
                    [B("Amount", "Số tiền"), B("Enter 500 for 500 a month.", "Nhập 500 nếu mỗi tháng trả 500.")],
                    [B("Note, if it needs one", "Ghi chú, nếu cần"), B("Paid with the first salary.", "Trả cùng kỳ lương đầu.")],
                ].map(([label, example]) => `<div class="lrn-kv2"><span>${esc(tx(label))}</span><b>${esc(tx(example))}</b></div>`).join("")}
            </details>`;
    },

    /* --------------------------------------- Settings › Hiring set-up
       hiring_setup.xml: the cards, the Stages list, the column presets, the
       switches and Who does what. */
    hiringsetup() {
        const u = PRACTICE.hiringsetup;
        const cards = u.cards.map(([l, icon]) => `<button class="lrn-setcard"><b>${ic(icon)}${esc(tx(l))}</b></button>`).join("");
        const stages = u.stages.map(([l, always], i) => `<div class="lrn-kv2"><span>${esc(tx(l))}${
            always ? DOT + esc(tx(B("always on", "luôn hiện"))) : ""}</span>${i === 1 ? `<b class="lrn-sub2">${esc(tx(u.meaning))}</b>` : ""}</div>`).join("");
        const presets = u.presets.map(([l, sub]) => `<span class="lrn-chip">${esc(tx(l))}${DOT}${esc(tx(sub))}</span>`).join("");
        const switches = u.switches.map(([l, on]) => `<div class="lrn-kv2"><span>${esc(tx(l))}</span><b class="lrn-chip ${on ? "ok" : ""}">${
            esc(tx(on ? B("On", "Bật") : B("Off", "Tắt")))}</b></div>`).join("");
        return `
            <div class="lrn-zhead"><div><h3>${esc(tx(B("Hiring set-up", "Thiết lập tuyển dụng")))}</h3>
                <p class="lrn-note">${esc(tx(u.lede))}</p></div><span class="lrn-push"></span>
                <button class="lrn-btn sm ghost" ${navAttr("hiring")}>${esc(tx(B("Back to the hiring board", "Quay lại bảng tuyển dụng")))}</button></div>
            <div class="lrn-setgrid" data-coach="hs-cards">${cards}</div>
            <div class="lrn-grid g2 top">
                <section class="lrn-panel" data-coach="hs-stages">
                    <h3>${ic("list-checks")}${esc(tx(B("Stages", "Giai đoạn")))}</h3>
                    ${stages}
                </section>
                <div class="lrn-ydock">
                    <section class="lrn-panel" data-coach="hs-presets">
                        <h3>${esc(tx(B("Which columns a new role shows", "Các cột mà một vị trí mới hiển thị")))}</h3>
                        <div class="lrn-strip">${presets}</div>
                        <button class="lrn-btn sm">${ic("plus")}${esc(tx(B("Add a template", "Thêm mẫu")))}</button>
                    </section>
                    <section class="lrn-panel" data-coach="hs-switches">
                        <h3>${esc(tx(B("Switches", "Công tắc")))}</h3>
                        ${switches}
                    </section>
                    <section class="lrn-panel" data-coach="hs-who">
                        <h3>${ic("users")}${esc(tx(B("Who does what", "Ai làm việc gì")))}</h3>
                        <p class="lrn-note">${esc(tx(u.who))}</p>
                    </section>
                </div>
            </div>
            <details class="lrn-panel">
                <summary>${esc(tx(B("Field examples", "Ví dụ cho từng mục")))}</summary>
                ${[
                    [B("Countries", "Quốc gia"), B("An handles local roles.", "An phụ trách vị trí trong nước.")],
                    [B("Who sees what", "Ai thấy gì"), B("Show answers but keep pay private.", "Cho xem câu trả lời nhưng giữ kín lương.")],
                    [B("Hiring connections", "Kết nối tuyển dụng"), B("Check the calendar for interviews.", "Kiểm tra lịch phỏng vấn.")],
                    [B("Currency and rates", "Tiền tệ và tỷ giá"), B("Compare offers in two currencies.", "So sánh lời mời bằng hai đồng tiền.")],
                    [B("Stages", "Giai đoạn"), B("Call the first interview a phone call.", "Đổi vòng đầu thành gọi điện.")],
                    [B("Application forms", "Mẫu đơn ứng tuyển"), B("Ask when they can start.", "Hỏi ngày có thể bắt đầu.")],
                    [B("Scorecards", "Phiếu đánh giá"), B("Score listening from one to five.", "Chấm nghe từ một đến năm.")],
                    [B("Emails and languages", "Email và ngôn ngữ"), B("Write an interview invitation.", "Viết thư mời phỏng vấn.")],
                    [B("Automations", "Tự động hoá"), B("Check which reminders are on.", "Xem lời nhắc nào đang bật.")],
                    [B("Who does what", "Ai làm việc gì"), B("A talent lead can change stages.", "Trưởng nhóm có thể đổi giai đoạn.")],
                    [B("Consent & retention", "Sự đồng ý & thời hạn lưu trữ"), B("Check when old applications expire.", "Xem khi nào hồ sơ cũ hết hạn.")],
                    [B("Before they join", "Trước khi vào làm"), B("Ask the manager to choose a buddy.", "Nhờ quản lý chọn người hỗ trợ.")],
                    [B("Channels", "Kênh đăng tin"), B("Prepare a job board.", "Chuẩn bị trang đăng việc.")],
                    [B("Agencies", "Đơn vị tuyển dụng"), B("Add the agency that finds drivers.", "Thêm đơn vị tìm tài xế.")],
                    [B("Careers page", "Trang tuyển dụng"), B("Preview a new banner on a phone.", "Xem thử ảnh bìa trên điện thoại.")],
                    [B("Hiring currency", "Tiền tệ tuyển dụng"), B("Use your budget currency.", "Dùng đồng tiền của ngân sách.")],
                    [B("Rates from", "Tỷ giá từ ngày"), B("Set new rates from 1 December.", "Dùng tỷ giá mới từ 1/12.")],
                    [B("Exchange rate", "Tỷ giá"), B("If one buys 25, type 25.", "Nếu một đổi được 25, nhập 25.")],
                    [B("Add a currency", "Thêm tiền tệ"), B("Add the currency of a new office.", "Thêm đồng tiền của văn phòng mới.")],
                    [B("Switch on", "Bật"), B("Check the three letters beside the rate.", "Kiểm tra ba chữ cái cạnh tỷ giá.")],
                    [B("Save rates", "Lưu tỷ giá"), B("Save December’s rates together.", "Lưu cùng lúc tỷ giá tháng 12.")],
                    [B("Saved rates", "Tỷ giá đã lưu"), B("Correct a typing error from Monday.", "Sửa số gõ nhầm hôm thứ Hai.")],
                ].map(([label, example]) => `<div class="lrn-kv2"><span>${esc(tx(label))}</span><b>${esc(tx(example))}</b></div>`).join("")}
            </details>`;
    },

    /* ------------------------------------------ Insights › Hiring
       hiring_numbers.xml: the one-sentence headline, the tiles, the offer
       funnel and who has waited longest. English in the product. */
    hiringnumbers() {
        const n = PRACTICE.hiringnumbers;
        const tiles = n.tiles.map(([l, v]) => kpiTile("trending-up", "", v, l)).join("");
        const funnel = n.funnel.map(([l, v], i) => `${i ? `<span class="lrn-rline"></span>` : ""}<span class="lrn-ystage"><b>${esc(N(v))}</b>${esc(tx(l))}</span>`).join("");
        const sections = n.sections.map((x) => `<span class="lrn-chip">${esc(tx(x))}</span>`).join("");
        const waiting = n.waiting.map(([who, stage, days]) => `<div class="lrn-kv2"><span>${esc(who)}${DOT}${esc(tx(stage))}</span><b>${esc(tx(days))}</b></div>`).join("");
        return `
            <div class="lrn-zhead" data-coach="hn-head"><p class="lrn-note">${esc(tx(n.lede))}</p><span class="lrn-push"></span>
                <button class="lrn-btn sm ghost">${ic("download")}${esc(tx(B("Download everything", "Tải xuống tất cả")))}</button></div>
            <div class="lrn-strip" data-coach="hn-filters"><span class="lrn-chip">${esc(tx(B("Every department", "Tất cả phòng ban")))}</span>
                <span class="lrn-chip">${esc(tx(B("Every country", "Tất cả quốc gia")))}</span><span class="lrn-chip">${esc(tx(B("Every recruiter", "Tất cả chuyên viên tuyển dụng")))}</span></div>
            <div class="lrn-ylocked" data-coach="hn-headline">${ic("sparkles")}<span>${esc(tx(n.headline))}</span></div>
            <div class="lrn-grid g3">${tiles}</div>
            <div class="lrn-panel" data-coach="rep-hn-funnel">
                <h3>${ic("trending-up")}${esc(tx(n.sections[0]))}</h3>
                <div class="lrn-ystages">${funnel}</div>
                <div class="lrn-strip">${sections}</div>
            </div>
            <div class="lrn-panel" data-coach="rep-hn-waiting">
                <h3>${ic("clock")}${esc(tx(n.sections[4]))}</h3>
                ${waiting}
            </div>`;
    },

    /* ------------------------------------------ Lifecycle › New joiners */
    joiners() {
        const j = PRACTICE.joiners;
        const cards = j.rows.map((r) => `
            <div class="lrn-yrole">
                <b>${esc(r.name)}</b><span class="lrn-sub2">${esc(tx(r.sub))}</span>
                <span class="lrn-chip ${r.warn ? "warn" : "ok"}">${esc(tx(r.chip))}</span>
            </div>`).join("");
        const li = (xs, done) => xs.map((x) => `<div class="lrn-kv2"><span>${done ? ic("check") : ic("clock")}${esc(tx(x))}</span></div>`).join("");
        return `
            <div class="lrn-zhead"><span class="lrn-push"></span>
                <button class="lrn-btn sm" data-coach="nj-run">${ic("play")}${esc(tx(B("Run today's steps", "Chạy các bước hôm nay")))}</button></div>
            ${quietNums(j.numbers, ATTR_NJ_NUMS)}
            <div class="lrn-steps" data-coach="nj-steps">${stepButtons(j.steps.map(([l, c], i) => ({ label: l, count: c, on: i === 0 })), B("", ""))}</div>
            <!-- FILTER W1 (2026-10-31): the shared filter panel. View tabs, a
                 Filters button that opens the left panel, the search. The
                 month, department and country chips moved into the panel. -->
            <div class="lrn-strip" data-coach="nj-filters">
                <span class="lrn-chip b">${esc(tx(B("All new joiners", "Tất cả nhân viên mới")))}</span>
                <span class="lrn-chip">${esc(tx(B("Still without a buddy", "Chưa có người đồng hành")))}</span>
                <span class="lrn-chip">${ic("sliders")}${esc(tx(B("Filters", "Bộ lọc")))}</span>
                <span class="lrn-chip">${ic("search")}${esc(tx(B("Search by name, team, buddy or HR contact…", "Tìm theo tên, nhóm, người đồng hành hoặc liên hệ nhân sự…")))}</span>
            </div>
            <div class="lrn-ywf">
                <div class="lrn-yroles lrn-ywfmain" data-coach="nj-list">${cards}</div>
                <aside class="lrn-panel lrn-ydock" data-coach="nj-drawer">
                    <h3>${esc(LATER.name)}</h3>
                    <div class="lrn-strip" data-coach="nj-buddy"><span class="lrn-chip">${esc(tx(B("HR contact", "Liên hệ nhân sự")))}</span><span class="lrn-chip ok">${
                        esc(tx(B("Buddy", "Người đồng hành")))}:${SP}${esc(EMP.mai.name)}</span></div>
                    <b>${esc(tx(B("Still to do", "Còn phải làm")))}</b>${li(j.todo, false)}
                    <b>${esc(tx(B("Done", "Hoàn tất")))}</b>${li(j.done, true)}
                    <b>${esc(tx(B("Conversations", "Trao đổi")))}</b>
                </aside>
            </div>`;
    },

    /* --------------------------------------------- Lifecycle › Probation */
    probation() {
        const p = PRACTICE.probation;
        /* LEARN REFRESH 2: a card's rail shows the same five stops as the
           numbered steps (pb_probation 446560e70), so the two never disagree. */
        const stops = [B("Peers", "Đồng nghiệp"), B("Answers", "Phản hồi"), B("Meeting", "Trao đổi"), B("Sign-off", "Phê duyệt"), B("Outcome", "Kết quả")];
        const cards = p.rows.map((r) => `<div class="lrn-yrole"><b>${esc(r.name)}</b><span class="lrn-sub2">${esc(tx(r.sub))}</span>
            <span class="lrn-strip">${stops.map((st, i) => `<span class="lrn-chip ${i < r.step ? "ok" : i === r.step ? "b" : ""}">${esc(tx(st))}</span>`).join("")}</span></div>`).join("");
        const verdicts = p.verdicts.map((v, i) => `<button class="lrn-btn sm ${i === 0 ? "pri" : "ghost"}">${esc(tx(v))}</button>`).join("");
        return `
            ${quietNums(p.numbers, ATTR_PR_NUMS)}
            <div class="lrn-steps" data-coach="pr-steps">${stepButtons(p.steps.map(([l, c], i) => ({ label: l, count: c, on: i === 3 })), B("", ""))}</div>
            <!-- FILTER W2 (2026-10-31): the shared filter panel. View tabs, a
                 Filters button that opens the left panel, the search, and the
                 applied filters as chips. The numbers and steps still filter. -->
            <div class="lrn-strip" data-coach="pr-filters">
                <span class="lrn-chip b">${esc(tx(B("All on probation", "Tất cả đang thử việc")))}</span>
                <span class="lrn-chip">${esc(tx(B("Ending within 7 days", "Kết thúc trong 7 ngày")))}</span>
                <span class="lrn-chip">${esc(tx(B("Waiting on a decision", "Đang chờ quyết định")))}</span>
                <span class="lrn-chip">${ic("sliders")}${esc(tx(B("Filters", "Bộ lọc")))}</span>
                <span class="lrn-chip">${ic("search")}${esc(tx(B("Search by name, job or team…", "Tìm theo tên, công việc hoặc nhóm…")))}</span>
            </div>
            <div class="lrn-ywf">
                <div class="lrn-yroles lrn-ywfmain" data-coach="pr-list">${cards}</div>
                <aside class="lrn-panel lrn-ydock">
                    <h3>${esc(LATER.name)}</h3>
                    <div class="lrn-kv2" data-coach="pr-peers"><span>${esc(tx(B("Colleagues asked", "Đồng nghiệp được hỏi")))}</span><b>${esc(tx(B("3 of 4 answered", "3/4 đã trả lời")))}</b></div>
                    <span class="lrn-sub2">${esc(tx(B("Decide", "Quyết định")))}</span>
                    <div class="lrn-strip" data-coach="pr-verdict">${verdicts}</div>
                </aside>
            </div>`;
    },

    /* ------------------------------------------ Lifecycle › Growth plans */
    growth() {
        const g = PRACTICE.growth;
        const cards = g.rows.map((r) => `<div class="lrn-yrole"><b>${esc(r.name)}</b><span class="lrn-sub2">${esc(tx(r.sub))}</span></div>`).join("");
        const states = [[B("On track", "Đúng hướng"), "ok"], [B("On track", "Đúng hướng"), "ok"], [B("At risk", "Có rủi ro"), "warn"]]
            .map(([l, t]) => `<span class="lrn-chip ${t}">${esc(tx(l))}</span>`).join("");
        return `
            ${quietNums(g.numbers, ATTR_GW_NUMS)}
            <div class="lrn-steps" data-coach="gw-steps">${stepButtons(g.steps.map(([l, c], i) => ({ label: l, count: c, on: i === 2 })), B("", ""))}</div>
            <!-- FILTER W1 (2026-10-31): the shared filter panel. The old
                 Open / Closed button is now the first two view tabs. -->
            <div class="lrn-strip" data-coach="gw-filters">
                <span class="lrn-chip b">${esc(tx(B("Open plans", "Kế hoạch đang mở")))}</span>
                <span class="lrn-chip">${esc(tx(B("Closed plans", "Kế hoạch đã đóng")))}</span>
                <span class="lrn-chip">${ic("sliders")}${esc(tx(B("Filters", "Bộ lọc")))}</span>
                <span class="lrn-chip">${ic("search")}${esc(tx(B("Search by name, template or reason…", "Tìm theo tên, mẫu kế hoạch hoặc lý do…")))}</span>
            </div>
            <div class="lrn-yroles" data-coach="gw-list">${cards}</div>
            <div class="lrn-panel" data-coach="gw-objectives">
                <h3>${ic("sprout")}${esc(tx(B("What has to change", "Điều cần thay đổi")))}</h3>
                <div class="lrn-strip">${states}</div>
            </div>`;
    },

    /* ----------------------------------------- Lifecycle › Contracts */
    contractends() {
        const c = PRACTICE.contractends;
        const cards = c.rows.map((r) => `<div class="lrn-yrole"><b>${esc(r.name)}</b><span class="lrn-sub2">${esc(tx(r.sub))}</span></div>`).join("");
        const choices = c.choices.map((v, i) => `<button class="lrn-btn sm ${i === 0 ? "pri" : "ghost"}">${esc(tx(v))}</button>`).join("");
        return `
            ${quietNums(c.numbers, ATTR_CL_NUMS)}
            <div class="lrn-steps" data-coach="cl-steps">${stepButtons(c.steps.map(([l, n], i) => ({ label: l, count: n, on: i === 1 })), B("", ""))}</div>
            <!-- FILTER W2 (2026-10-31): the shared filter panel. View tabs, a
                 Filters button that opens the left panel, the search, and the
                 applied filters as chips. The numbers and steps still filter. -->
            <div class="lrn-strip" data-coach="cl-filters">
                <!-- CONTRACTLIFE SCOPE (2026-11-04): the board says what it
                     counts — contracts with an end date — and offers the
                     open-ended ones and all of them as tabs of their own. -->
                <span class="lrn-chip b">${esc(tx(B("With an end date", "Có ngày kết thúc")))}</span>
                <span class="lrn-chip">${esc(tx(B("Nobody has decided", "Chưa ai quyết định")))}</span>
                <span class="lrn-chip">${esc(tx(B("Interns and contractors", "Thực tập sinh và nhà thầu")))}</span>
                <span class="lrn-chip">${esc(tx(B("Open-ended", "Không thời hạn")))}</span>
                <span class="lrn-chip">${esc(tx(B("All contracts", "Tất cả hợp đồng")))}</span>
                <span class="lrn-chip">${ic("sliders")}${esc(tx(B("Filters", "Bộ lọc")))}</span>
                <span class="lrn-chip">${ic("search")}${esc(tx(B("Search by name, job, team or contract…", "Tìm theo tên, công việc, nhóm hoặc hợp đồng…")))}</span>
            </div>
            <div class="lrn-ywf">
                <div class="lrn-yroles lrn-ywfmain" data-coach="cl-list">${cards}</div>
                <aside class="lrn-panel lrn-ydock">
                    <h3>${esc(EMP.duc.name)}</h3>
                    <button class="lrn-btn sm" data-coach="cl-raise">${esc(tx(B("Raise the decision", "Nêu quyết định")))}</button>
                    <div class="lrn-strip" data-coach="cl-decide">${choices}</div>
                </aside>
            </div>`;
    },

    /* --------------------------------------------- Lifecycle › Exits
       The board a learner can press: four desks sign off, and the final
       settlement waits for all four — here, for Finance. */
    exits() {
        const e = PRACTICE.exits;
        const lights = e.desks.map((d) => `<span class="lrn-chip ${d.done ? "ok" : "warn"}">${d.done ? ic("check") : ic("clock")}${esc(tx(d.k))}</span>`).join("");
        const desks = e.desks.map((d) => `<div class="lrn-kv2"><span>${esc(tx(d.k))}</span><b class="${d.done ? "" : "lrn-yw"}">${esc(tx(d.what))}</b></div>`).join("");
        return `
            <div class="lrn-zhead"><span class="lrn-push"></span>
                <button class="lrn-btn sm">${ic("play")}${esc(tx(B("Run today's steps", "Chạy các bước hôm nay")))}</button></div>
            ${quietNums(e.numbers, ATTR_EX_NUMS)}
            <div class="lrn-steps" data-coach="ex2-steps">${stepButtons(e.steps.map(([l, c], i) => ({ label: l, count: c, on: i === 1 })), B("", ""))}</div>
            <!-- FILTER W2 (2026-10-31): the shared filter panel. View tabs, a
                 Filters button that opens the left panel, the search, and the
                 applied filters as chips. The numbers and steps still filter. -->
            <div class="lrn-strip" data-coach="ex2-filters">
                <span class="lrn-chip b">${esc(tx(B("All leaving", "Tất cả người nghỉ việc")))}</span>
                <span class="lrn-chip">${esc(tx(B("Clearances still open", "Xác nhận bàn giao còn mở")))}</span>
                <span class="lrn-chip">${esc(tx(B("Ready to settle", "Sẵn sàng quyết toán")))}</span>
                <span class="lrn-chip">${ic("sliders")}${esc(tx(B("Filters", "Bộ lọc")))}</span>
                <span class="lrn-chip">${ic("search")}${esc(tx(B("Search by name, job or team…", "Tìm theo tên, công việc hoặc nhóm…")))}</span>
            </div>
            <div class="lrn-ywf">
                <div class="lrn-yroles lrn-ywfmain" data-coach="ex2-list">
                    <div class="lrn-yrole" ${ATTR_EX_CARD}>
                        <b>${ic("log-out")}${esc(e.leaver.name)}</b>
                        <span class="lrn-sub2">${esc(tx(e.leaver.role))}${DOT}${esc(tx(B("last day", "ngày làm cuối")))}${SP}${esc(e.leaver.last)}</span>
                        <span class="lrn-sub2">${esc(tx(B("Signed off by", "Được ký tắt bởi")))}</span>
                        <div class="lrn-strip" data-coach="ex2-clearance">${lights}</div>
                    </div>
                </div>
                <aside class="lrn-panel lrn-ydock" data-coach="rep-ex-desks">
                    <h3>${esc(e.leaver.name)}</h3>
                    ${desks}
                    <div class="lrn-yclean" data-coach="ex2-settle">
                        <p class="lrn-note">${esc(tx(B("The final settlement waits for all four.", "Quyết toán cuối cùng chờ đủ cả bốn bên.")))}</p>
                        <button class="lrn-btn sm pri" disabled="disabled">${esc(tx(B("Close settlement", "Chốt quyết toán")))}</button>
                        <button class="lrn-btn sm ghost" ${ATTR_EX_OPEN}>${esc(tx(B("Open the settlement", "Mở quyết toán")))}</button>
                    </div>
                    <div class="lrn-kv2" data-coach="ex2-handover"><span>${esc(tx(B("Handover", "Bàn giao công việc")))}</span><b>${esc(tx(B("2 of 3 done", "2/3 đã xong")))}</b></div>
                </aside>
            </div>`;
    },

    /* ------------------------------------------------ Home › Ask HR
       NAV P3d — the board HR answers from: the numbers, the four steps a
       question moves through, and the cards at New, newest first. The one
       nobody has yet carries Take it, as on the real board (ah-* anchors). */
    askhr() {
        const a = PRACTICE.askhr;
        const nums = a.numbers.concat([[a.median[0], tx(a.median[1])]]);
        const cards = a.cards.map((c) => `<div class="lrn-yrole" data-coach="ah-card">
                <b>${ic("message-circle")}${esc(c.num)}${DOT}${esc(c.name)}</b>
                <span class="lrn-sub2">${esc(tx(c.dept))}</span>
                <span>${esc(tx(c.q))}</span>
                <span class="lrn-strip"><span class="lrn-chip">${esc(tx(c.cat))}</span><span class="lrn-chip ${c.late ? "a" : ""}">${ic("clock")}${esc(tx(c.age))}</span>${c.owner
                    ? `<span class="lrn-chip b">${ic("user-check")}${esc(tx(c.owner))}</span>`
                    : `<span class="lrn-chip a">${ic("user")}${esc(tx(B("Nobody has it yet", "Chưa ai nhận")))}</span>`}</span>
                ${c.owner ? "" : `<button class="lrn-btn sm pri" ${c.late ? ATTR_AH_TAKE : ""}>${esc(tx(B("Take it", "Nhận xử lý")))}</button>`}
            </div>`).join("");
        return `
            ${quietNums(nums, ATTR_AH_NUMS)}
            <div class="lrn-steps" data-coach="ah-steps">${stepButtons(a.steps.map(([l, c], i) => ({ label: l, count: c, on: i === 0 })), B("questions", "câu hỏi"))}</div>
            <!-- FILTER wave 4 (2026-10-31): the shared filter panel. View tabs
                 (Open questions, Nobody has it yet, Mine…), the Filters button
                 that opens the left panel, and the search. The steps above
                 still pick a step. -->
            <div class="lrn-strip" data-coach="ah-filters">
                <span class="lrn-chip b">${esc(tx(B("Open questions", "Câu hỏi đang mở")))}</span>
                <span class="lrn-chip a">${esc(tx(B("Nobody has it yet", "Chưa ai nhận")))}</span>
                <span class="lrn-chip">${esc(tx(B("Mine", "Của tôi")))}</span>
                <span class="lrn-chip">${ic("sliders")}${esc(tx(B("Filters", "Bộ lọc")))}</span>
                <span class="lrn-chip">${ic("search")}${esc(tx(B("Find a number, a name or a word", "Tìm số, tên hoặc một từ")))}</span>
            </div>
            <div class="lrn-yroles">${cards}</div>`;
    },

    /* ==================================================================
       LEARN REFRESH step 5 — AFTER THE RUN. Pay Run › Results, Deliver,
       Calendar, Awards, each drawn as its own template draws it inside the
       hub, with the product's anchors (rs-*, dl-*, pc-*, aw-*).
       ================================================================== */
    results() {
        const r = PRACTICE.afterrun.results;
        const head = r.cols.map((c) => `<th><span>${esc(tx(c[1]))}</span><i>${esc(c[0])}</i></th>`).join("");
        const rows = r.rows.map((row) => `<tr><th>${esc(row.name)}<i>${esc(row.code)}</i></th>${
            row.vals.map((v, i) => `<td>${esc(N(v))}${i === row.vals.length - 1
                ? `<em class="${row.delta >= 0 ? "up" : "down"}">${row.delta >= 0 ? "▲" : "▼"}${SP}${esc(N(Math.abs(row.delta)))}</em>` : ""}</td>`).join("")}</tr>`).join("");
        return `
            <div class="lrn-zhead"><span class="lrn-chip">${ic("grid")}${esc(tx(RUN.name))}</span><span class="lrn-push"></span>
                <span class="lrn-strip" data-coach="rs-head">
                    <button class="lrn-btn sm">${ic("grid")}${esc(tx(B("Payruns", "Các đợt lương")))}</button>
                    <button class="lrn-btn sm pri">${ic("download")}${esc(tx(B("Export to Excel", "Xuất ra Excel")))}</button>
                </span></div>
            <div class="lrn-strip">
                <span class="lrn-chip">${ic("search")}${esc(tx(B("Search employee…", "Tìm kiếm nhân viên…")))}</span>
                <span class="lrn-chip">${esc(tx(B("All departments", "Tất cả phòng ban")))}</span>
                <button class="lrn-chip b" data-coach="rs-compare">${ic("trending-up")}${esc(tx(B("Compare payslips", "So sánh phiếu lương")))}</button>
                <span class="lrn-sub2"><b>${N(RUN.employees)}</b>${SP}${esc(T("employees"))}</span>
            </div>
            <div class="lrn-panel lrn-rtwrap" data-coach="rs-grid">
                <table class="lrn-rtable"><thead><tr><th>${esc(tx(B("Employee", "Nhân viên")))}</th>${head}</tr></thead>
                <tbody>${rows}</tbody></table>
                <p class="lrn-note">${esc(tx(B(
                    "Four of the run's forty-eight rows. Read only: a row opens that person's payslip, and nothing here can be changed.",
                    "Bốn trong bốn mươi tám dòng của đợt. Chỉ để đọc: một dòng mở phiếu lương của người đó, và không gì ở đây sửa được.")))}</p>
            </div>`;
    },

    deliver() {
        const d = PRACTICE.afterrun.deliver;
        return `
            <div class="lrn-zhead"><span class="lrn-chip">${esc(tx(RUN.name))}</span><span class="lrn-push"></span>
                <span class="lrn-sub2">${esc(tx(B("Total net", "Tổng thực nhận")))}${SP}<b class="lrn-money">${esc(M(RUN.totalNet))}</b></span></div>
            <div class="lrn-grid g2 top">
                <section class="lrn-panel">
                    <h3>${ic("landmark")}${esc(tx(B("Money out", "Chi tiền")))}</h3>
                    <p class="lrn-note">${esc(tx(EN("The file the bank pays from, and the go-ahead to send it")))}</p>
                    <div class="lrn-panel" data-coach="dl-bank">
                        <b>${ic("file-text")}${esc(tx(B("Bank file", "Tệp ngân hàng")))}</b>
                        <div class="lrn-strip"><span class="lrn-chip ok"><b>${N(d.ready)}</b>${SP}${esc(tx(B("payslips ready", "phiếu lương đã sẵn sàng")))}</span>
                            <span class="lrn-chip"><b>${N(d.leftOut)}</b>${SP}${esc(tx(EN("left out")))}</span></div>
                        <div class="lrn-kv2"><span>${esc(tx(B("Company debit account", "Tài khoản ghi nợ của công ty")))}</span><b>${esc(d.bank)}${SP}·${SP}${esc(d.account)}</b></div>
                        <button class="lrn-btn sm pri">${esc(tx(B("Prepare bank file for approval", "Tạo tệp ngân hàng để duyệt")))}</button>
                    </div>
                    <div class="lrn-panel" data-coach="dl-release">
                        <b>${ic("banknote")}${esc(tx(B("Payment release", "Lệnh chuyển tiền")))}</b>
                        <p class="lrn-note">${esc(tx(EN("Waiting for the bank file")))}</p>
                        <button class="lrn-btn sm" disabled="disabled">${esc(tx(B("Send the release for approval", "Gửi lệnh chuyển tiền đi duyệt")))}</button>
                    </div>
                </section>
                <section class="lrn-panel" data-coach="dl-slips">
                    <h3>${ic("mail")}${esc(tx(B("Payslips out", "Phiếu lương ra")))}</h3>
                    <p class="lrn-note">${esc(tx(B("Password-protected PDFs by email", "Tệp PDF được bảo vệ bằng mật khẩu qua email")))}</p>
                    <span class="lrn-chip"><b>${N(RUN.employees)}</b>${SP}${esc(tx(B("recipients", "người nhận")))}</span>
                    <p class="lrn-note">${esc(tx(B("Each PDF is locked with a per-employee password", "Mỗi tệp PDF được khóa bằng mật khẩu cho mỗi nhân viên")))}</p>
                    <button class="lrn-btn sm pri">${ic("send")}${esc(tx(B("Send payslips for approval", "Gửi phiếu lương đi duyệt")))}</button>
                </section>
            </div>`;
    },

    paycal() {
        const c = PRACTICE.afterrun.paycal;
        const cards = c.months.map((m) => `<div class="lrn-panel lrn-pcard ${m.closed ? "closed" : ""}${SP}${m.next ? "next" : ""}">
            <b>${esc(tx(m.m))}</b><span class="lrn-chip ${m.closed ? "" : "ok"}">${esc(tx(m.closed ? B("Closed", "Đã đóng") : B("Open", "Mở")))}</span>
            <span class="lrn-sub2">${esc(tx(B("Closes", "Ngày chốt")))}${SP}${esc(m.closes)}</span>
            <span class="lrn-sub2">${esc(tx(B("Paid", "Đã trả")))}${SP}${esc(m.paid)}</span></div>`).join("");
        const until = tx(B("days until changes close for", "ngày nữa là chốt nhận thay đổi cho")) + SP + tx(c.month);
        return `
            <div class="lrn-herocta" data-coach="pc-hero">
                ${ic("clock")}
                <span><b>${N(c.days)}${SP}${esc(tx(B("days", "ngày")))}</b><br>
                    <span class="lrn-sub2">${esc(until)}</span><br>
                    <span class="lrn-sub2">${esc(tx(B("Changes close", "Chốt nhận thay đổi")))}${SP}${esc(c.closes)}${SP}·${SP}${esc(tx(B("people are paid", "trả lương")))}${SP}${esc(c.paid)}</span></span>
            </div>
            ${quietNums(c.counts, "")}
            <div class="lrn-grid g4" data-coach="pc-months">${cards}</div>`;
    },

    awards() {
        const a = PRACTICE.afterrun.awards;
        const rows = a.rows.map((r) => `<tr><th>${esc(r.who)}</th><td>${esc(tx(r.kind))}</td><td>${esc(M(r.amount))}</td>
            <td>${esc(tx(r.paidIn))}</td><td>${esc(tx(r.approval))}</td><td>${esc(tx(r.where))}</td><td>${esc(tx(r.run))}</td></tr>`).join("");
        const cols = [B("Who", "Ai"), B("Kind", "Loại"), B("Amount", "Số tiền"), B("Paid in", "Trả trong"),
                      B("Approval", "Phê duyệt"), B("Where it has got to", "Đã đến bước nào"), B("Pay run", "Đợt lương")]
            .map((c) => `<th>${esc(tx(c))}</th>`).join("");
        return `
            <div class="lrn-zhead"><span class="lrn-push"></span>
                <button class="lrn-btn sm ghost">${ic("list-checks")}${esc(tx(B("All awards", "Tất cả khoản thưởng")))}</button>
                <button class="lrn-btn sm ghost" data-coach="aw-put">${ic("send")}${esc(tx(B("Put into a pay run", "Đưa vào đợt lương")))}</button>
                <button class="lrn-btn sm pri">${ic("plus")}${esc(tx(B("New award", "Khoản thưởng mới")))}</button></div>
            ${quietNums(a.counts, "")}
            <div data-coach="aw-steps"><div class="lrn-steps">${stepButtons(a.steps.map(([l, n]) => ({ label: l, count: n })), B("", ""))}</div></div>
            <!-- FILTER W1 (2026-10-31): the shared filter panel, as on
                 Employees. View tabs, a Filters button that opens the left
                 panel, the search. The kind chips moved into the panel. -->
            <div class="lrn-strip" data-coach="aw-filters">
                <span class="lrn-chip b">${esc(tx(B("All awards", "Tất cả khoản thưởng")))}</span>
                <span class="lrn-chip">${esc(tx(B("Waiting for approval", "Chờ phê duyệt")))}</span>
                <span class="lrn-chip">${ic("sliders")}${esc(tx(B("Filters", "Bộ lọc")))}</span>
                <span class="lrn-chip">${ic("search")}${esc(tx(B("Find a person or a reason…", "Tìm một người hoặc một lý do…")))}</span>
            </div>
            <div class="lrn-panel lrn-rtwrap" data-coach="aw-table">
                <table class="lrn-rtable"><thead><tr>${cols}</tr></thead><tbody>${rows}</tbody></table>
            </div>`;
    },
};

/* ------------------------------------------ setup-replica helpers (step 3)
   Attributes held as constants for the same reason ATTR_IMPMATCH is: a
   quoted attribute inside an interpolation trips the minifier. */
const ATTR_BP_ADDED = 'data-coach="rep-bp-added"';
const ATTR_JNY_FILE = 'data-coach="rep-jny-file"';
const ATTR_JNY_FEED = 'data-coach="rep-jny-feed"';
const ATTR_JNY_SCHEME = 'data-coach="rep-jny-scheme"';
const ATTR_AM_PAYROW = 'data-coach="rep-am-payrow"';
/* LEARN REFRESH step 4 — attributes drawn inside an interpolation, held as
   constants for the same minifier reason as the step 3 ones above. */
const ATTR_PR_GUIDE = 'data-coach="rep-pr-guide"';
const ATTR_PR_CAL = 'data-coach="rep-pr-cal"';
const ATTR_PR_SEND = 'data-coach="rep-pr-send"';
const ATTR_HI_NEXT = 'data-coach="hi-next"';
const ATTR_HI_CARD = 'data-coach="hi-card"';
const ATTR_HI_REQ = 'data-coach="hi-reqchip"';
const ATTR_HB_CARD = 'data-coach="hb-card"';
const ATTR_HB_NUMS = 'data-coach="rep-hb-numbers"';
const ATTR_HI_NUMS = 'data-coach="hi-numbers"';
const ATTR_NJ_NUMS = 'data-coach="nj-numbers"';
const ATTR_PR_NUMS = 'data-coach="pr-numbers"';
const ATTR_GW_NUMS = 'data-coach="gw-numbers"';
const ATTR_CL_NUMS = 'data-coach="cl-numbers"';
const ATTR_EX_NUMS = 'data-coach="ex2-numbers"';
const ATTR_EX_CARD = 'data-coach="rep-ex-card"';
const ATTR_AH_NUMS = 'data-coach="ah-glance"';
const ATTR_AH_TAKE = 'data-coach="ah-take"';
const ATTR_EX_OPEN = 'data-coach="rep-ex-open"';
/* LEARN REFRESH step 5 */
const ATTR_PE_ROWCONTRACT = 'data-coach="pe-rowcontract"';

/* DOCSTUDIO close-out (2026-11-26) — anchors laid only on one row or card of
   a practice copy, held as constants so the registry scan sees them. */
const ATTR_DS_GROUP = 'data-coach="ds-group"';
const ATTR_DH_PRINTS = 'data-coach="dh-prints"';
const ATTR_DM_PRINTS = 'data-coach="dm-prints"';
const ATTR_DH_WITH = 'data-coach="dh-with"';
const ATTR_DH_SIGN = 'data-coach="dh-sign"';
const ATTR_DS_PAGE = 'data-coach="ds-page"';

/* Build a report's top bar (report_builder.xml `pbrb-top`): back to All
   reports, the report's name, then its tools — Undo, Share, Make a copy,
   Delete, Excel, the two buttons other modules register into it (My Excel
   layout from pb_excel_layout, PDF from pb_report_pdf) and Save. Shared by
   the three Build a report practice copies. */
function rbTopBar() {
    return `<div class="lrn-ddbar" data-coach="rb-top">
        <button class="lrn-btn sm ghost" aria-label="${esc(tx(B("All reports", "Tất cả báo cáo")))}">${ic("chevron-left")}</button>
        <span class="lrn-ddname">${esc(PRACTICE.reportbuilder.name)}</span>
        <span class="lrn-push"></span>
        <span class="lrn-strip" data-coach="rb-tools">
            <button class="lrn-btn sm ghost" aria-label="${esc(tx(B("Undo", "Hoàn tác")))}">${ic("undo")}</button>
            <button class="lrn-btn sm ghost">${ic("users")}${esc(tx(B("Share", "Chia sẻ")))}</button>
            <button class="lrn-btn sm ghost" aria-label="${esc(tx(B("Make a copy", "Tạo bản sao")))}">${ic("copy")}</button>
            <button class="lrn-btn sm ghost" aria-label="${esc(tx(B("Delete", "Xóa")))}">${ic("trash-2")}</button>
            <button class="lrn-btn sm ghost">${ic("file-spreadsheet")}${esc(tx(B("Excel", "Excel")))}</button>
            <button class="lrn-btn sm ghost" data-coach="xl-button">${ic("file-spreadsheet")}${esc(tx(B("My Excel layout", "Mẫu Excel của tôi")))}${ic("chevron-down")}</button>
            <button class="lrn-btn sm ghost" data-coach="pd-button">${ic("file-text")}${esc(tx(B("PDF", "PDF")))}</button>
            <button class="lrn-btn sm pri">${ic("save")}${esc(tx(B("Save", "Lưu")))}</button>
        </span>
    </div>`;
}

/* The Document studio's designer (doc_studio.xml `Designer`), for a letter
   or — `offer` — for an offer letter (pb_doc_studio_hiring's extensions:
   Preview with · An offer, the offer's own fields with the pay lines table,
   the candidate's signature line), with the Hiring offer panel's language
   choice drawn under it. A letter draws the Page tab open under Preview. */
function docDesignerHTML(offer) {
    const d = PRACTICE.docstudio;
    const fld = (label, value, pay) => `<div class="lrn-ddf"><span>${esc(tx(label))}${pay ? ic("lock") : ""}</span><small>${esc(tx(value))}</small></div>`;
    const grp = (label, rows) => `<div class="lrn-ddsec">${esc(tx(label))}</div>${rows.join("")}`;
    const fields = offer
        ? [grp(B("Candidate", "Ứng viên"), [fld(B("Candidate name", "Tên ứng viên"), EN(d.candidate))]),
           grp(B("Job", "Công việc"), [fld(B("Job title", "Chức danh"), EN("Store supervisor"))]),
           grp(B("Pay", "Lương"), [fld(B("Monthly total", "Tổng mỗi tháng"), EN("15,000,000 ₫")), fld(B("Pay lines table", "Bảng các khoản lương"), B("3 lines", "3 dòng"))]),
           grp(B("Dates", "Ngày tháng"), [fld(B("Start date", "Ngày bắt đầu"), EN("01/12/2026"))])]
        : [grp(B("Employee", "Nhân viên"), [fld(B("Full name", "Họ và tên"), EN(EMP.mai.name)), fld(B("Country of work", "Quốc gia làm việc"), B("Vietnam", "Việt Nam"))]),
           grp(B("Job", "Công việc"), [fld(B("Job title", "Chức danh"), EN("Cashier")), fld(B("Manager", "Quản lý"), EN(EMP.trang.name))]),
           grp(B("Contract", "Hợp đồng"), [fld(B("Monthly pay", "Lương tháng"), EN("12,000,000 ₫"), true)]),
           grp(B("Dates", "Ngày tháng"), [fld(B("Joining date", "Ngày vào làm"), EN("01/03/2024"))]),
           grp(B("This document", "Tài liệu này"), [fld(B("Last working day", "Ngày làm việc cuối cùng"), B("When the letter is made", "Khi lập thư"))]),
           grp(B("Your own fields", "Trường riêng của bạn"), [fld(EN("DEMO Shirt size"), EN("M"))])];
    const chip = (label) => `<span class="lrn-ddchip">${esc(tx(label))}</span>`;
    const body = offer
        ? `<p>Dear${SP}${chip(B("Candidate name", "Tên ứng viên"))},</p>
           <p>We are pleased to offer you the role of${SP}${chip(B("Job title", "Chức danh"))}, starting on${SP}${chip(B("Start date", "Ngày bắt đầu"))}.</p>
           <p class="lrn-panel lrn-zdrop">${ic("table")}${esc(tx(B("Pay lines table", "Bảng các khoản lương")))}</p>`
        : `<p>To whom it may concern,</p>
           <p>This is to confirm that${SP}${chip(B("Full name", "Họ và tên"))}${SP}worked with us as${SP}${chip(B("Job title", "Chức danh"))}${SP}from${SP}${
               chip(B("Joining date", "Ngày vào làm"))}${SP}to${SP}${chip(B("Last working day", "Ngày làm việc cuối cùng"))}.</p>`;
    const rule = offer
        ? B("Only when Country is Indonesia", "Chỉ khi Quốc gia là Indonesia")
        : B("Only when Country of work is Indonesia", "Chỉ khi Quốc gia làm việc là Indonesia");
    const when = `<div class="lrn-ddwhen"><span class="lrn-ddpill">${ic("eye")}${esc(tx(rule))}</span>
        <p>This letter follows the labour rules of the Republic of Indonesia.</p></div>`;
    const candidate = offer
        ? `<div class="lrn-ddsign" ${ATTR_DH_SIGN}><b>${esc(d.candidate)}</b><span>${esc(tx(B("Signature and date", "Chữ ký và ngày")))}</span></div>`
        : "";
    const who = offer
        ? `<b>${ic("briefcase")}${esc(d.offerRef)}</b><span class="lrn-sub2">${esc(d.candidate)}${DOT}Store supervisor</span>`
        : `<b>${ic("user")}${esc(EMP.mai.name)}</b><span class="lrn-sub2">Cashier</span>`;
    const with_ = offer ? B("An offer", "Một lời mời") : B("A person", "Một người");
    const tb = [["undo", null], [null, B("Text", "Văn bản")], [null, EN("B")], [null, EN("I")], [null, EN("U")], ["table", null], [null, B("Field", "Trường")]]
        .map(([i, l]) => `<button class="lrn-btn sm ghost">${i ? ic(i) : ""}${l ? esc(tx(l)) : ""}</button>`).join("");
    const page = offer ? "" : `
        <div class="lrn-panel lrn-zdialog" ${ATTR_DS_PAGE}>
            <h3>${ic("layers")}${esc(tx(B("Page", "Trang")))}${DOT}${esc(tx(B("drawn open", "đang mở sẵn")))}</h3>
            <span class="lrn-ddsw on"><i></i>${esc(tx(B("Letterhead", "Tiêu đề thư")))}</span>
            <div class="lrn-ddsec">${esc(tx(B("Margins", "Lề trang")))}</div>
            <div class="lrn-strip"><span class="lrn-chip b">${esc(tx(B("Normal", "Bình thường")))}</span><span class="lrn-chip">${esc(tx(B("Narrow", "Hẹp")))}</span><span class="lrn-chip">${esc(tx(B("Wide", "Rộng")))}</span></div>
            <div class="lrn-ddsec">${esc(tx(B("Font", "Phông chữ")))}</div>
            <div class="lrn-strip"><span class="lrn-chip">${esc(tx(B("Clean", "Gọn gàng")))}</span><span class="lrn-chip">${esc(tx(B("Friendly", "Thân thiện")))}</span><span class="lrn-chip b">${esc(tx(B("Classic serif", "Có chân cổ điển")))}</span><span class="lrn-chip">${esc(tx(B("Modern", "Hiện đại")))}</span></div>
            <div class="lrn-ddsec">${esc(tx(B("Text size", "Cỡ chữ")))}${DOT}${esc(tx(B("Signature block", "Phần chữ ký")))}</div>
            <div class="lrn-strip"><span class="lrn-chip b">13</span><span class="lrn-chip">${esc(tx(B("No signature block", "Không có phần chữ ký")))}</span><span class="lrn-chip b">${esc(tx(B("Name and title", "Tên và chức danh")))}</span><span class="lrn-chip">${esc(tx(B("With a signature image", "Có ảnh chữ ký")))}</span></div>
        </div>`;
    const hiring = offer ? `
        <div class="lrn-panel">
            <span class="lrn-sub2">${esc(tx(B("Hiring", "Tuyển dụng")))}${ARROW}${esc(tx(B("Offer", "Lời mời")))}${DOT}${esc(d.candidate)}</span>
            <div class="lrn-strip">
                <button class="lrn-btn sm ghost">${ic("plus")}${esc(tx(B("Add a line", "Thêm một dòng")))}</button>
                <span class="lrn-chip">${esc(d.offer)}${ic("chevron-down")}</span>
                <span class="lrn-chip b" data-coach="dh-lang">${esc(tx(B("Language: Tiếng Việt, automatic (the language they applied in)", "Ngôn ngữ: Tiếng Việt, tự động (ngôn ngữ họ dùng khi ứng tuyển)")))}${ic("chevron-down")}</span>
                <button class="lrn-btn sm ghost">${ic("eye")}${esc(tx(B("Read the letter", "Đọc thư")))}</button>
            </div>
        </div>` : "";
    const tag = offer
        ? `<span class="lrn-chip">${esc(tx(B("Built-in wording", "Nội dung có sẵn")))}</span>`
        : `<span class="lrn-chip b">${esc(tx(B("Your wording", "Nội dung của bạn")))}</span>`;
    const hidden = offer ? "" : `<span class="lrn-ddchip">${esc(tx(B("Last working day — filled in when the letter is made", "Ngày làm việc cuối cùng — được điền khi lập thư")))}</span>`;
    return `
        <div class="lrn-ddbar" data-coach="ds-top">
            <button class="lrn-btn sm ghost" ${navAttr("docstudio")}>${ic("chevron-left")}${esc(tx(B("All documents", "Tất cả tài liệu")))}</button>
            <span class="lrn-ddname">${esc(offer ? d.offer : d.letter)}</span>
            ${tag}
            <span class="lrn-push"></span>
            <button class="lrn-btn sm ghost">${ic("copy")}${esc(tx(B("Make a copy for…", "Tạo bản sao cho…")))}</button>
            <button class="lrn-btn sm ghost">${ic("rotate-ccw")}${esc(tx(B("Built-in wording", "Nội dung có sẵn")))}</button>
            <button class="lrn-btn sm pri">${ic("save")}${esc(tx(B("Save", "Lưu")))}${SP}<kbd>⌘S</kbd></button>
        </div>
        <div class="lrn-dd3">
            <aside class="lrn-panel lrn-ddside" data-coach="ds-fields">
                <b>${esc(tx(B("Fields", "Trường")))}</b>
                <span class="lrn-sub2">${esc(tx(B("Click to add at the cursor, or drag onto the page.", "Nhấn để thêm tại con trỏ, hoặc kéo vào trang.")))}</span>
                <span class="lrn-chip">${ic("search")}${esc(tx(B("Find a field", "Tìm trường")))}</span>
                ${fields.join("")}
                <span class="lrn-sub2">${esc(tx(B("While typing, press", "Khi đang gõ, nhấn")))}${SP}<kbd>/</kbd>${SP}${esc(tx(B("to pick a field.", "để chọn một trường.")))}</span>
            </aside>
            <div>
                <div class="lrn-strip" data-coach="ds-langs">
                    <span class="lrn-chip b">${esc(tx(B("Main wording · English (US)", "Nội dung chính · English (US)")))}</span>
                    <span class="lrn-chip">Tiếng Việt</span>
                    <span class="lrn-chip">Bahasa Indonesia</span>
                    <span class="lrn-push"></span>
                    <span class="lrn-sub2">${esc(tx(B("Written in", "Viết bằng")))}</span><span class="lrn-chip">English (US)${ic("chevron-down")}</span>
                </div>
                <div class="lrn-strip" data-coach="ds-toolbar">${tb}
                    <button class="lrn-btn sm">${ic("eye")}${esc(tx(B("Show only when…", "Chỉ hiện khi…")))}</button></div>
                <div class="lrn-ddpaper" data-coach="ds-paper">
                    <div class="lrn-ddlh">${ic("home")}<span><b>Hoa Sen Retail Co.</b><br>${esc(tx(B("Hà Nội, Vietnam", "Hà Nội, Việt Nam")))}</span></div>
                    <p class="lrn-sub2">26/11/2026</p>
                    <p><b>${esc(offer ? d.offer : d.letter)}</b></p>
                    ${body}
                    ${when}
                    <div class="lrn-ddsign"><b>Hoa Sen Retail Co.</b><span>${esc(tx(B("Authorised signatory", "Người ký được ủy quyền")))}</span></div>
                    ${candidate}
                </div>
            </div>
            <aside class="lrn-ddside">
                <div class="lrn-strip"><span class="lrn-chip b">${ic("eye")}${esc(tx(B("Preview", "Xem trước")))}</span><span class="lrn-chip">${ic("layers")}${esc(tx(B("Page", "Trang")))}</span></div>
                <div class="lrn-panel" data-coach="ds-preview">
                    <div class="lrn-strip" ${offer ? ATTR_DH_WITH : ""}><span class="lrn-sub2">${esc(tx(B("Preview with", "Xem trước với")))}</span>${ic(offer ? "briefcase" : "user")}<b>${esc(tx(with_))}</b></div>
                    <div class="lrn-strip">${who}<span class="lrn-push"></span><span class="lrn-chip">${esc(tx(B("Change", "Đổi")))}${ic("chevron-down")}</span></div>
                    <div class="lrn-kv2"><span>${ic("languages")}${esc(tx(B("Language", "Ngôn ngữ")))}</span><b>${esc(tx(B("Tiếng Việt (their language)", "Tiếng Việt (ngôn ngữ của họ)")))}</b></div>
                    <span class="lrn-sub2">${esc(tx(B("This is the language their letter is made in.", "Đây là ngôn ngữ dùng để lập thư cho họ.")))}</span>
                    <div class="lrn-strip">${ic("eye-off")}<span>${esc(tx(B("1 paragraph is hidden for this person", "1 đoạn bị ẩn với người này")))}</span>
                        <span class="lrn-ddsw"><i></i>${esc(tx(B("Show them faded", "Hiện mờ")))}</span></div>
                    ${hidden}
                    <button class="lrn-btn sm pri">${ic("download")}${esc(tx(B("Download a sample PDF", "Tải PDF mẫu")))}</button>
                    <span class="lrn-sub2">${esc(tx(B("Nothing is saved, filed or sent from here.", "Không có gì được lưu, lưu hồ sơ hay gửi đi từ đây.")))}</span>
                </div>
                ${page}
                ${hiring}
            </aside>
        </div>`;
}

/* The quiet numbers row every Lifecycle board opens with: small, grey, one
   line — a count and its words, never a tile. `attr` is the board's own
   anchor (a constant above, so the registry scan sees it). */
function quietNums(list, attr) {
    return `<div class="lrn-ynums" ${attr}>${list.map(([k, v]) => `<span><b>${esc(N(v))}</b>${SP}${esc(tx(k))}</span>`).join("")}</div>`;
}

/* People › Pay's own tabs: Bands, Fairness, Review, Changes. */
function payTabs(on) {
    const tabs = [B("Bands", "Khoảng lương"), B("Fairness", "Công bằng"), B("Review", "Xét lương"), B("Changes", "Thay đổi")];
    const screens = ["paybands", "paybands", "payreview", "payreview"];
    return `<div class="lrn-zmodes" data-coach="pp-tabs">${tabs.map((t, i) => `<button class="lrn-lens ${i === on ? "on" : ""}" ${
        navAttr(screens[i])}>${esc(tx(t))}</button>`).join("")}</div>`;
}
const ATTR_WF_FLAG = 'data-coach="rep-wf-flag"';
const ATTR_WF_FIX = 'data-coach="rep-wf-fix"';
const ATTR_WF_ASIS = 'data-coach="rep-wf-asis"';


/* ------------------------------------------------- the Settings page parts
   SETTINGSFLOW P5. Shared by `hub_settings` (Later on) and
   `hub_settings_first` (First time). Words are the product's own
   (pb_settings settings_studio.js / .xml and its vi_VN.po). */

/* The switch. Its other side carries `data-nav`, so a press moves the
   sandbox to the other mode — and in the new-company walkthrough, pressing
   First time is the step's own click (rep-set-first). Held as constants for
   the rjsmin reason ATTR_IMPMATCH gives. */
const ATTR_SET_FIRST = 'data-coach="rep-set-first" data-nav="hub_settings_first"';
const ATTR_SET_LATER = 'data-nav="hub_settings"';
/* A needed step not done yet: the product draws an empty circle. */
const RING_EMPTY = '<i class="lrn-zring"></i>';

/** Every main Settings step, in rail order: [{g: group, c: step}]. */
function setSteps(hub) {
    const out = [];
    for (const g of hub.lenses) {
        for (const c of g.cats || []) {
            out.push({ g, c });
        }
    }
    return out;
}

/** A sentence with a count in it, in the reader's language ("{n}"). */
function setCount(pair, n) {
    return tx(pair).replace("{n}", N(n));
}

/** "3 of 4" / "3/4", as the product's rail heading writes it. */
function setOf(done, total) {
    return tx(B("{d} of {t}", "{d}/{t}")).replace("{d}", N(done)).replace("{t}", N(total));
}

/** "3 of 4 needed done" — the meter, the side card and a menu tile. */
function setNeededWords(done, total) {
    return tx(B("{d} of {t} needed done", "Đã xong {d}/{t} bước cần làm"))
        .replace("{d}", N(done)).replace("{t}", N(total));
}

/** The small ring the product draws (GsRing): full when set up. */
function setRing(done, total) {
    const pct = total ? Math.round((100 * done) / total) : 100;
    return `<i class="lrn-zring on" style="--lrn-zring:${pct}%"></i>`;
}

/** Title, the meter (First time only) and the First time / Later on switch. */
function setTop(first, meter) {
    const words = meter ? `<span class="lrn-chip b">${esc(meter)}</span>` : "";
    return `<div class="lrn-zhead lrn-zsettop">
        <h3>${ic("settings")}${esc(tx(B("Settings", "Cài đặt")))}</h3>${words}
        <span class="lrn-push"></span>
        <div class="lrn-seg" role="group" aria-label="${esc(tx(B("How this page is shown", "Cách trang này hiển thị")))}">
            <button aria-pressed="${first}" ${first ? "" : ATTR_SET_FIRST}>${esc(tx(B("First time", "Lần đầu")))}</button>
            <button aria-pressed="${!first}" ${first ? ATTR_SET_LATER : ""}>${esc(tx(B("Later on", "Về sau")))}</button>
        </div>
    </div>`;
}

/** Find a setting: a field in the product; drawn, and quiet, here. */
function setFind() {
    const place = tx(B("Settings", "Cài đặt")) + " › " + tx(B("Find a setting", "Tìm một cài đặt"));
    return `<button class="lrn-zsetfind quiet" ${quietAttr(place)}>${ic("search")}<span>${
        esc(tx(B("Find a setting", "Tìm một cài đặt")))}</span></button>`;
}

/** One step on the rail: opens its replica, or says where it lives. */
function setRailRow(hub, g, c, state, status) {
    const attr = c.screen ? navAttr(c.screen)
        : quietAttr(tx(hub.label) + " › " + tx(g.label) + " › " + tx(c.label));
    const sub = status ? tx(status) : c.card ? tx(c.card) : "";
    const mark = state === "done" ? ic("check") : state === "cur" ? ic("arrow-right") : "";
    return `<button class="lrn-zrailrow lrn-zsetrow ${state}${SP}${c.screen ? "" : "quiet"}" ${attr}>
        <span class="lrn-wdot">${mark}</span><span><b>${esc(tx(c.label))}</b>${
        sub ? `<br><span class="lrn-sub2">${esc(sub)}</span>` : ""}</span></button>`;
}

function bpTop(b) {
    return `<div class="lrn-zhead">
        <b>${esc(b.name)}</b><code class="lrn-faint">${esc(b.code)}</code>
        <span class="lrn-push"></span>
        <span class="lrn-chip ok" data-coach="bp-status">${esc(tx(b.saved))}</span>
        <button class="lrn-btn sm ghost">${esc(tx(B("Skip to the grid", "Chuyển đến lưới")))}</button>
        <button class="lrn-btn sm">${esc(tx(B("Save & close", "Lưu và đóng")))}</button>
    </div>`;
}

function bpRail(at) {
    const steps = [
        [B("Start", "Bắt đầu"), B("Name, starter, who you pay", "Tên, điểm bắt đầu, trả lương cho ai")],
        [B("Pay rules", "Quy tắc lương"), B("Components, tax, calendar", "Thành phần, thuế, lịch")],
        [B("Connect", "Kết nối"), B("Sources, payslip, approvals", "Nguồn dữ liệu, phiếu lương, phê duyệt")],
        [B("Outputs", "Đầu ra"), B("Every formula, one table", "Mọi công thức, một bảng")],
        [B("Test", "Kiểm thử"), B("Try the days that aren't ordinary", "Thử những ngày không bình thường")],
        [B("Finish", "Hoàn thành"), B("Review and open", "Xem lại và mở")],
    ].map(([l, h], i) => `
        <div class="lrn-zrailrow ${i < at ? "done" : i === at ? "cur" : ""}">
            <span class="lrn-wdot">${i < at ? ic("check") : i + 1}</span>
            <span><b>${esc(tx(l))}</b><br><span class="lrn-sub2">${esc(tx(h))}</span></span>
        </div>`).join("");
    return `<nav class="lrn-zbprail" data-coach="bp-rail">
        <span class="lrn-zeyebrow">${esc(tx(B("New configuration", "Cấu hình mới")))}</span>${steps}</nav>`;
}

function bpFoot(step, label, comps) {
    const line = tx(B("Step", "Bước")) + SP + N(step) + SP + tx(B("of 6", "trên 6")) + DOT
        + N(comps) + SP + tx(B("components", "thành phần"));
    return `<div class="lrn-zhead lrn-zfoot" data-coach="bp-foot">
        <span class="lrn-sub2">${esc(line)}</span><span class="lrn-push"></span>
        <button class="lrn-btn sm pri">${esc(tx(label))}${ic("arrow-right")}</button>
    </div>`;
}

/* "See it in someone's pay". `ticked` draws the after-state and carries the
   before/after pair for the lesson's tick moment (engine/visuals.js). */
function bpPay(b, ticked) {
    const p = b.pay;
    const shown = ticked ? p.after : p.before;
    const delta = ticked
        ? `<span class="lrn-chip ok">+${esc(M(p.delta))}</span>` : "";
    const lines = p.lines.map((l) => `<div class="lrn-cr"><span>${esc(tx(l.k))}</span><b>${esc(M(l.v))}</b></div>`).join("");
    return `<aside class="lrn-panel lrn-zpay" data-coach="bp-pay">
        <div class="lrn-zeyebrow">${esc(tx(B("See it in someone's pay", "Xem ngay trên lương của một người")))}</div>
        <b>${esc(p.who)}</b><span class="lrn-sub2">${esc(tx(p.sub))}</span>
        <span class="lrn-sub2">${esc(tx(B("Estimated take-home pay", "Thực nhận ước tính")))}</span>
        <div class="lrn-zpaynum"><b data-coach="rep-bp-paynum" data-from="${p.before}" data-to="${p.after}">${esc(M(shown))}</b>${delta}</div>
        <div class="lrn-calc">${lines}</div>
        <p class="lrn-note">${esc(tx(B("Calculated by the real payroll engine from this configuration. Sample data only.",
            "Tính bằng chính bộ máy tính lương từ cấu hình này. Chỉ là dữ liệu mẫu.")))}</p>
    </aside>`;
}

/* Insights › Explorer › Compare schemes, with the money switch
   (explorer.xml `pbex-money`): each scheme in its own money, and the one
   converted figure the group currency adds — never a sum of two monies. */
function compareHTML() {
    const g = PRACTICE.group;
    const rows = g.compare.map((r) => {
        const own = r.cur === "VND" ? M(r.own) : N(r.own) + SP + r.cur;
        const conv = r.group ? `<span class="lrn-sub2">≈${SP}${esc(M(r.group))}${SP}${
            esc(tx(B("in the group currency", "theo đồng tiền tập đoàn")))}</span>` : "";
        return `<div class="lrn-cr"><span>${esc(r.name)}</span><b>${esc(own)}</b>${conv}</div>`;
    }).join("");
    return `
            <div class="lrn-panel" data-coach="rep-ex-compare">
                <h3>${ic("git-merge")}${esc(tx(B("Compare schemes", "So sánh các chương trình lương")))}</h3>
                <div class="lrn-seg" data-coach="ex-money">
                    <button aria-pressed="false">${esc(tx(B("Group currency", "Đồng tiền của tập đoàn")))}</button>
                    <button aria-pressed="true">${esc(tx(B("Each in its own money", "Mỗi bên theo đồng tiền của mình")))}</button>
                </div>
                <p class="lrn-note">${esc(tx(B("Two currencies, kept apart: these are different monies. Switch to Group currency to add them up.",
                    "Hai đồng tiền, để riêng: đây là những đồng tiền khác nhau. Chuyển sang Đồng tiền của tập đoàn để cộng chúng lại.")))}</p>
                <div class="lrn-calc">${rows}</div>
            </div>`;
}

function mapTop(m, headline) {
    const tabs = [
        B("System fields → Scheme", "Trường hệ thống → Chương trình lương"), B("Transformations", "Chuyển đổi"),
        B("Spreadsheet columns → Scheme", "Cột bảng tính → Chương trình lương"), B("Employee & contract ⇆", "Nhân viên & hợp đồng ⇆"),
        B("Who is paid by what", "Ai được trả lương theo phương án nào"), B("Mid ↔ End cycle", "Giữa ↔ Cuối chu kỳ"),
        B("Component treatment", "Xử lý thành phần"), B("Journey", "Hành trình"),
    ];
    const screenOf = { 2: "mapping_sheet", 6: "treatment", 7: "mapping" };
    const on = { mapping: 7, mapping_sheet: 2, treatment: 6 }[CURRENT_SCREEN];
    const pills = tabs.map((t, i) => {
        const attr = screenOf[i] ? navAttr(screenOf[i]) : quietAttr(tx(B("Mapping", "Ánh xạ")) + " › " + tx(t));
        return `<button class="lrn-lens ${i === on ? "on" : ""}${SP}${screenOf[i] ? "" : "quiet"}" ${attr}>${esc(tx(t))}</button>`;
    }).join("");
    const count = headline ? N(m.header.fed) + SP + tx(B("fed", "đã có nguồn")) : N(m.sheetColumns.length) + SP + tx(B("mapped", "đã nối"));
    return `
        <div class="lrn-zstory" data-coach="mp-story">
            <span class="lrn-zend"><span class="lrn-zeyebrow">${esc(tx(B("From", "Từ")))}</span><b>${ic("database")}${esc(tx(m.from))}</b></span>
            <span class="lrn-zwire"><span>${esc(count)}</span></span>
            <span class="lrn-zend to"><span class="lrn-zeyebrow">${esc(tx(B("To", "Đến")))}</span><b>${ic("calculator")}${esc(m.to)}</b></span>
        </div>
        <div class="lrn-zmodes" data-coach="mp-modes">${pills}</div>`;
}

/* ---------------------------------------------------------------------- shell
   LEARN REFRESH step 2. The rail and the tabs of TODAY's product. `visible` is
   the set of station keys the LEARNER can reach — it comes from the server,
   which asks the real hubs — so a greyed tab here is the reader's own access,
   not a guess about it.

   EVERY CONTROL ON THE RAIL AND THE TAB STRIP DOES SOMETHING OR SAYS WHY NOT.
   A tab this practice company has a screen for carries `data-nav` (the
   sandbox switches to it; a lesson says the lesson moves the screen for you);
   a tab it does not carries `data-quiet` and a tooltip, and pressing it says
   where it lives in the real app. */
function navAttr(screen) {
    return `data-nav="${esc(screen)}"`;
}

function quietAttr(place) {
    return `data-quiet="${esc(place)}" title="${esc(T("replicaQuietTip"))}"`;
}

/** The hub (rail item) and tab a replica screen lives under. A sub-screen
 *  borrows its owner's place, and Settings screens live under the Settings
 *  page with the category they came from. */
function placeOf(screen) {
    const sub = SUB_SCREENS[screen];
    const id = sub ? sub.owner : screen;
    for (const hub of MENU) {
        if (hub.screen === id) {
            return { hub, lens: null, cat: null };
        }
        for (const lens of hub.lenses) {
            if (lens.screen === id || (lens.also || []).includes(id)
                || (lens.sub || []).some((s) => s.screen === id)) {
                return { hub, lens, cat: null };
            }
            // NAV P2 — a Settings group holds its categories as `cats`.
            const cat = (lens.cats || []).find((c) => c.screen === id || (c.also || []).includes(id));
            if (cat) {
                return { hub, lens, cat };
            }
        }
    }
    return { hub: MENU[0], lens: null, cat: null };
}

/** The first screen a hub opens on, or "" when the practice company has none. */
function hubEntry(hub) {
    if (hub.screen) {
        return hub.screen;
    }
    const lens = hub.lenses.find((l) => l.screen);
    return lens ? lens.screen : "";
}

export function screenTitle(id) {
    const sub = SUB_SCREENS[id];
    if (sub) {
        return tx(sub.label);
    }
    const { hub, lens, cat } = placeOf(id);
    const tab = cat || lens;
    // SETTINGSFLOW P5 — a menu's Settings tab names the step it opened.
    const step = !cat && lens && lens.step ? " › " + tx(lens.step) : "";
    return tab ? tx(hub.label) + " › " + tx(tab.label) + step : tx(hub.label);
}

export function shellHTML(screen, opts) {
    const o = opts || {};
    const visible = o.visible || new Set();
    CURRENT_SCREEN = screen;

    const here = placeOf(screen);
    let lastSection = null;
    const rail = MENU.map((hub) => {
        const entry = hubEntry(hub);
        const on = hub === here.hub;
        const section = hub.section && hub.section !== lastSection
            ? `<div class="lrn-sec">${esc(tx(hub.section))}</div>` : "";
        if (hub.section) {
            lastSection = hub.section;
        }
        const attr = entry ? navAttr(entry) : quietAttr(tx(hub.label));
        return `${section}<button class="lrn-item ${on ? "on" : ""}${SP}${entry ? "" : "quiet"}" ${attr}>${
            ic(hub.icon)}<span>${esc(tx(hub.label))}</span></button>`;
    }).join("");

    // The tab strip of the page being shown — or, on a Settings screen, the
    // breadcrumb back to the category page, because Settings has no tabs.
    let strip = "";
    if (here.hub.page && here.lens) {
        // NAV P2 — Settings › group › category when the screen is a category.
        const groupCrumb = here.cat
            ? `<span>${esc(tx(here.lens.label))}</span><span>›</span>` : "";
        strip = `<div class="lrn-crumb">
            <button class="lrn-link" ${navAttr(here.hub.screen)}>${ic("chevron-left")}${esc(tx(here.hub.label))}</button>
            <span>›</span>${groupCrumb}<b>${esc(tx((here.cat || here.lens).label))}</b></div>`;
    } else if (!here.hub.page) {
        const tabs = here.hub.lenses.map((l) => {
            const cur = l === here.lens;
            const seen = !l.screen || !!o.free || !!o.guided || visible.has(l.screen);
            const attr = l.screen ? navAttr(l.screen) : quietAttr(tx(here.hub.label) + " › " + tx(l.label));
            const off = seen ? "" : "off";
            return `<button class="lrn-lens ${cur ? "on" : ""}${SP}${l.screen ? "" : "quiet"}${SP}${off}"
                role="tab" aria-selected="${cur}" ${attr}>${esc(tx(l.label))}</button>`;
        }).join("");
        const subs = here.lens && here.lens.sub
            ? `<div class="lrn-subtabs">${here.lens.sub.map((s) => `<button class="lrn-lens ${
                s.screen === screen ? "on" : ""}" ${navAttr(s.screen)}>${esc(tx(s.label))}</button>`).join("")}</div>`
            : "";
        // SETTINGSFLOW P5 — a menu's Settings tab opens one of its steps:
        // the crumb says which ("Payroll › Settings › Insurance & Tax").
        const stepCrumb = here.lens && here.lens.step
            ? `<div class="lrn-crumb"><span>${esc(tx(here.hub.label))}</span><span>›</span><span>${
                esc(tx(here.lens.label))}</span><span>›</span><b>${esc(tx(here.lens.step))}</b></div>` : "";
        strip = `<div class="lrn-lensbar" role="tablist" data-coach="rep-tabs">${tabs}</div>${subs}${stepCrumb}`;
    }
    const note = o.note
        ? `<div class="lrn-shellnote" role="status">${ic("info")}<span>${esc(o.note)}</span></div>` : "";

    const body = SCREENS[screen] ? SCREENS[screen]() : "";
    const blocked = !o.guided && here.lens && !visible.has(screen);
    // ONE practice banner. The sandbox (`free`) already carries its own
    // watermark, which says the same thing about the whole surface; a second
    // banner stacked under it said it twice (owner's screenshot, step 2).
    const banner = o.free ? ""
        : `<div class="lrn-pbanner" data-coach="rep-banner">${ic("shield-check")}<span>${esc(T("practiceBanner"))}</span></div>`;

    return `
    <div class="lrn-shell">
        <aside class="lrn-sb" data-coach="rep-nav" aria-label="${esc(tx(B("Payobook navigation", "Điều hướng Payobook")))}">
            <!-- ERRORS E4-4. The replica's own brand mark. It is a DRAWING of
                 the product the learner is about to use, so it has to carry
                 whatever that product is called for them — routed through tx()
                 (and so through _t and the debranding seams) rather than
                 written down. -->
            <div class="lrn-brand"><span class="lrn-mark">${ic("zap")}</span><span>${esc(tx("Payobook"))}</span></div>
            <div class="lrn-catch"><b>Hoa Sen Retail Co.</b>${esc(tx(B("Vietnam", "Việt Nam")))}</div>
            ${rail}
            <div class="lrn-foot">${esc(tx(B("Practice data · not your company", "Dữ liệu thực hành · không phải công ty của bạn")))}</div>
        </aside>
        <div class="lrn-main">
            ${banner}
            <div class="lrn-mhead">
                <h2>${esc(tx(here.hub.label))}</h2>
                <span class="lrn-sub">${esc(tx(B("Practice company — demo data", "Công ty thực hành — dữ liệu mô phỏng")))}</span>
            </div>
            ${strip}${note}
            <div class="lrn-screen">${blocked ? blockedHTML() : body}</div>
        </div>
    </div>`;
}

function blockedHTML() {
    return `<div class="lrn-panel lrn-blocked">
        <h3>${ic("lock")}${esc(T("notVisible"))}</h3>
        <p class="lrn-note">${esc(T("notVisibleBody"))}</p>
        <p class="lrn-note">${esc(tx(B(
            "You can still read what this screen does, and what it would take to be given access.",
            "Bạn vẫn có thể đọc màn hình này làm gì, và cần gì để được cấp quyền truy cập.")))}</p>
    </div>`;
}

/* ------------------------------------------------------- the practice view
   LEARNOS Phase 5. The free-roam sandbox's builder, and it is the LAST thing
   in this file on purpose: `tests/test_practice.py` reads from its `export`
   line to the end of the file and asserts that the body contains no branch of
   any kind. That is what "unconditional" means here — not "we always pass the
   flag", but "there is no flag, and no expression that could evaluate to no
   watermark". A state that hides the mark cannot be written, because there is
   nothing in this function for a state to reach.

   Everything else about the view is deliberately the ordinary shell: the same
   replica, the same anchors, the same screens a lesson stands on. Only the
   menu is different (`free`), because a sandbox whose menu is greyed out is a
   sandbox with one screen in it. `note` is what the shell says after a press
   on a tab the practice company does not have. */
export function practiceShellHTML(screen, visible, note) {
    const mark = `<div class="lrn-watermark" data-coach="rep-watermark">${
        ic("shield-check")}<span>${esc(T("practiceWatermark"))}</span></div>`;
    return mark + shellHTML(screen, { guided: true, free: true, visible: visible, note: note });
}
