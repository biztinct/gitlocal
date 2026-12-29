// Run with node pb_payruns/tests/js/board.test.mjs. No application or database.
import { check, load, mount, summary } from "../../../pb_learn/tests/js/harness.mjs";

const pb = globalThis.__pb;
const stub = pb.stub;
const localization = { decimalPoint: ".", thousandsSep: "," };
pb.stub = spec => {
    if (spec === "@web/core/l10n/localization") return { localization };
    // Keep named fields until the screen passes the amount to sprintf.
    if (spec === "@web/core/l10n/translation") {
        return { _t: (text, ...args) => args.length ? stub(spec)._t(text, ...args) : text };
    }
    if (spec === "@web/core/utils/strings") {
        return { sprintf: (text, fields) => text.replace(/%\((\w+)\)s/g, (_, key) => fields[key]) };
    }
    if (spec === "@pb_filter_kit/js/filter_kit") return { useFilterKit: () => ({ total: 1 }) };
    return stub(spec);
};
const { PbPayruns } = await load("@pb_payruns/js/payruns");
const board = await mount(PbPayruns, {}, {}, { start: false });
check(board.kit.noun === "pay run", "one run uses the singular");
board.kit.total = 2;
check(board.kit.noun === "pay runs", "the noun follows the current total");
const card = { currency: "$", currency_name: "USD", net: 90, gross: 110, deductions: 20, employees: 1 };
const cost = amount => board.peekFigures({ ...card, employer_cost: amount }).find(f => f.key === "cost");
check(!cost(null) && cost(0).v === "$0" && cost(15).v === "$15", "absent, zero and positive contributions");
board.state.listRows = [{ ...card, id: 1 }, { ...card, id: 2, currency_name: "AUD" }];
board.state.view = "list";
board.state.selected = { 1: true, 2: true };
check(board.bulk.net === "", "two dollar currencies cannot be combined");
board.state.listRows[1].currency_name = "USD";
check(board.bulk.net === "$180 net", "two runs in one currency can be added");
const response = { type: "ir.actions.client", tag: "display_notification",
    params: { message: "Sent", next: { type: "ir.actions.client", tag: "reload" } } };
const actions = [];
let reloads = 0;
board.orm = { call: async () => response };
board.action = { doAction: async action => actions.push(action) };
board.reloadAll = async () => { reloads++; };
await board._run("action_approval_submit", 1);
check(actions[0].params.message === "Sent" && !actions[0].params.next && reloads === 1,
    "submit keeps the message and refreshes only the board once");
await board._run("action_open_payroll_report", 1);
check(actions[1].params.next.tag === "reload", "other actions keep their original follow-up");
const approval = { with: "Demo Reviewer", steps: [{ status: "active", with: ["Demo Reviewer"] }] };
check(board.route({ approval }).withText === "Waiting for Demo Reviewer" &&
    board.peekRoute({ approval })[0].meta === "Waiting for Demo Reviewer", "card and drawer name the reviewer");
const { PbPayrunScreen } = await load("@pb_payruns/js/payrun_screen");
const screen = new PbPayrunScreen();
check(screen.selectLabel("Sam") === "Select Sam" && screen.payslipLabel("Sam") === "Payslip for Sam",
    "the selection and payslip labels include the person's name");
screen.state = { data: { money: { currency_warning: "Multiple currencies" }, header: { symbol: "$" } } };
check(screen.money(200) === "—", "a mixed run cannot show a total under a single currency symbol");
screen.state.data.money.currency_warning = "";
check(screen.money(200) === "$200", "a single-currency run still shows its figures");
const { PbPayrunsKanbanController } = await load("@pb_payruns/js/payruns_kanban");
const kanban = new PbPayrunsKanbanController();
kanban.pbState = { currency: "₫" };
for (const [point, mark] of [[".", ","], [",", "."], [",", "\u202f"], [",", "\u00a0"], [",", " "],
                             [".", "'"], [".", "|"], [".", ""], [",", false]]) {
    Object.assign(localization, { decimalPoint: point, thousandsSep: mark });
    const sep = mark || "";
    screen.state.data.header = { symbol: "₫", decimals: 0 };
    const compact = "₫50" + point + "2";
    check(board.money(50200000, "₫") === compact + "M", "board shows " + compact);
    check(kanban.pbMoney(50200000) === compact + "M", "kanban shows " + compact);
    check(screen.short(50200000) === compact + "m", "open run shows " + compact);
    check(screen.short(2e9) === "₫2bn" && screen.short(20e9) === "₫20bn", "whole billions keep integer zeros");
    check(screen.money(50200000) === "₫" + ["50", "200", "000"].join(sep), "full dong total uses the group mark");
    screen.state.data.header = { symbol: "$", decimals: 2 };
    const full = "1" + sep + "234" + point + "50";
    check(screen.money(-1234.5) === "−$" + full && screen.moneyBare(-1234.5) === full,
        "signed and bare figures use matching separators and currency precision");
    const signed = "−$" + full;
    const short = "$1" + point + "2 million";
    const sentence = `2 people received ${signed}, out of ${short}.`;
    screen.state.data.money.sentence = sentence;
    const parts = screen.sentenceParts;
    check(parts.map(p => p.t).join("") === sentence &&
        parts.filter(p => p.b).map(p => p.t).join("/") === ["2 people", signed, short].join("/"),
        "the complete amount is bold without adjacent punctuation");
}
summary();
