// Run with node --test tools/tests/backoffice_review.test.mjs. No browser or server.
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";

const read = path => readFileSync(new URL("../../" + path, import.meta.url), "utf8");
const source = (module, file) => read("pb_" + module + "/static/src/js/" + file + ".js");
const wizard = source("payrun_wizard", "payrun_wizard");
const close = source("mission", "pb_close_lens");
const runs = source("payruns", "payruns");
const home = source("dashboard", "pb_dashboard");

function method(text, signature) {
    const start = text.indexOf("\n    " + signature);
    assert.notEqual(start, -1, signature);
    return text.slice(start, text.indexOf("\n    }", start + 1) + 6);
}

function fn(text, name) {
    const start = text.indexOf("function " + name + "(");
    assert.notEqual(start, -1, name);
    return text.slice(start, text.indexOf("\n}", start) + 2);
}

// Use the same grouping, rounding and decimal helpers that the web client runs.
function numbers(decimalPoint, thousandsSep) {
    const strings = read("web/static/src/core/utils/strings.js");
    const body = read("web/static/src/core/utils/numbers.js")
        .replace(/^import .*;$/gm, "").replace(/^export /gm, "");
    return runInNewContext(fn(strings, "intersperse") + "\n" + body + "\nformatFloat", {
        l10n: { decimalPoint, thousandsSep, grouping: [3, 0] },
    });
}

test("wizard, quick look and weekly close use the same number settings", () => {
    for (const [point, group, million] of [[".", ",", "M"], [",", ".", " triệu"], [",", ".", " jt"]]) {
        const context = {
            formatFloat: numbers(point, group),
            _t: (s, value) => s === "%sM" ? value + million : s.replace("%s", value),
        };
        const compact = runInNewContext("(" + fn(wizard, "formatMoney") + ")", context);
        const board = runInNewContext("({" + method(runs, "fullMoney(b)") + ",\n" +
            runs.match(/    int\(n\) \{.*\}/)[0] + "})", context);
        const week = runInNewContext("({" + ["hours(v)", "money(v)", "deltaLabel(row)"]
            .map(s => method(close, s)).join(",") + "})", context);
        week.handoff = { currency: "₫" };
        assert.equal(compact({ symbol: "₫" }, 50155500), "₫50" + point + "2" + million);
        assert.equal(compact({ symbol: "₹" }, 4500), "₹5K");
        assert.equal(board.fullMoney({ net: 50155500, currency: "₫", currency_name: "VND" }),
            "₫" + ["50", "155", "500"].join(group) + " VND");
        assert.equal(week.money(12461538), "₫" + ["12", "461", "538"].join(group));
        assert.equal(week.hours(120), "120" + point + "0");
        assert.equal(week.deltaLabel({ delta: -8 }), "−8" + point + "0");
        assert.equal(week.deltaLabel({ delta: 0 }), "0" + point + "0");
    }
});

test("extra run date, confirmation actions and total come from the active language", () => {
    const messages = [];
    const methods = ["_suggestedName(kind)", "_confirmOverwrite(res)", "get computedLabel()"];
    const w = runInNewContext("({" + methods.map(s => method(wizard, s)).join(",") + "})", {
        ConfirmationDialog: class {},
        today: () => 29,
        formatDate(day, options) {
            assert.equal(options.format, "d MMM yyyy");
            return day + " thg 12 2026";
        },
        _t(key, values) {
            messages.push(key);
            return key.replace(/%\((\w+)\)s/g, (_, k) => values[k]);
        },
    });
    w.chosenScheme = { name: "Example" };
    assert.equal(w._suggestedName("extra"), "Extra run — Example — 29 thg 12 2026");
    w.dialog = { add(dialog, opts) { assert.equal(opts.body, "example"); } };
    w._confirmOverwrite({ message: "example" });
    assert.deepEqual(messages.slice(-3), ["Payroll already exists", "Clean and Run", "Cancel"]);
    w.state = { summary: { computed: 2, count: 3 } };
    w.num = String;
    assert.equal(w.computedLabel, "Computed 2 of 3 payslips");
});

test("extra slips do not inflate people, progress or missing account totals", () => {
    const view = runInNewContext("({" + method(home, "get heroFig()") + "})", {
        segs: () => [], int: String,
        _t: (s, args) => args ? s.replace(/%\((\w+)\)s/g, (_, key) => args[key]) : s,
    });
    view.state = {};
    view.months = [];
    view.monthName = () => "December";
    view.period = { expected: 3, prepared: 4, prepared_people: 3 };
    assert.equal(view.heroFig.aria, "4 payslips prepared for 3 people");
    assert.equal(view.heroFig.prog, 100);
    view.period = { expected: 4, prepared: 4, prepared_people: 2 };
    assert.equal(view.heroFig.prog, 50);
    view.period = { expected: 3, prepared: 2, prepared_people: 2 };
    assert.equal(view.heroFig.aria, "2 of 3 payslips prepared");
    const bankNote = runInNewContext("(" + fn(home, "bankNote") + ")");
    const cards = [{ id: 1, no_bank: 3 }, { id: 2, no_bank: 1 }, { state: "cancel", no_bank: 5 }];
    assert.equal(bankNote(cards, 3).more, 0);
    assert.equal(bankNote(cards, 4).more, 1);
});

test("Fix carries a single day and the employee into the exception query", () => {
    const lens = runInNewContext("({" + method(close, "fix(row)") + "})");
    const hub = runInNewContext("({" + method(source("time_hub", "time_hub"), "_arrival()") + "})");
    const board = runInNewContext("({" + method(source("attendance_flow", "pb_attendance_flow"), "_windowArgs()") + "})");
    board.wf = { weekStart: "2026-12-28", departmentId: 8 };
    lens.ctxSvc = { set(patch) { Object.assign(board.wf, patch); } };
    lens.props = { onHandOff(tab, context) {
        assert.equal(tab, "time");
        hub.props = { action: { context } };
    } };
    hub.lensKeys = ["exceptions"];
    lens.fix({ date: "2027-01-02", employee_id: 5 });
    const arrival = hub._arrival();
    assert.ok(arrival.hideDrawer);
    board.props = { embedded: true };
    board.onlyDay = { iso: arrival.onlyDay };
    assert.deepEqual([...board._windowArgs()], ["2027-01-02", "2027-01-02", 8, 5]);
    hub.props.action.context = { pb_lens: "exceptions", pb_focus: "queue" };
    assert.ok(!hub._arrival().onlyDay);
});

test("only an advisory check has a tooltip", () => {
    const board = runInNewContext("({" + method(runs, "checks(b)") + "})", { _t: s => s });
    const rows = board.checks({ state: "draft", ready: true, checks: [{ advisory: true }] });
    assert.ok(rows[0].tip);
    assert.equal(rows[1].tip, undefined);
    assert.match(read("pb_payruns/static/src/xml/payruns.xml"), /t-att-title="c\.tip or undefined"/);
});
