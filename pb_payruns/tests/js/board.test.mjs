// Run with node pb_payruns/tests/js/board.test.mjs. No application or database.
import { check, load, mount, summary } from "../../../pb_learn/tests/js/harness.mjs";

const pb = globalThis.__pb;
const stub = pb.stub;
pb.stub = spec => spec === "@pb_filter_kit/js/filter_kit" ? { useFilterKit: () => ({ total: 1 }) } : stub(spec);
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
summary();
