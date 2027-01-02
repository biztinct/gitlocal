// Run with node pb_new_hire/tests/js/studio_display.test.mjs.
import fs from "node:fs";
import vm from "node:vm";
import { check, load, summary, ROOT } from "../../../pb_learn/tests/js/harness.mjs";

globalThis.luxon = vm.runInNewContext(fs.readFileSync(ROOT + "/web/static/lib/luxon/luxon.js", "utf8") + "\nluxon");
const localization = { code: "en_US" };
const stub = globalThis.__pb.stub;
globalThis.__pb.stub = spec => spec === "@web/core/l10n/localization" ? { localization } : stub(spec);
const util = "@pb_new_hire/js/studio_util";
const { fmtDay } = await load(util);
for (const [code, expected] of [["en_US", "27 Dec 2026"], ["vi_VN", "27 thg 12 2026"], ["id_ID", "27 Des 2026"]]) {
    localization.code = code;
    check(fmtDay("2026-12-27") === expected, code + " includes day, local month and year", fmtDay("2026-12-27"));
}
check(!fmtDay("") && !fmtDay("bad"), "no invalid date label");
const { NewHireStudio } = await load("@pb_new_hire/js/new_hire_studio", [util]);
const studio = new NewHireStudio();
studio.nh = { result: { pending: true } };
studio.draftStatus = () => ({ state: "todo", text: "Optional" });
check(studio.status("docs").state === "todo", "a pending request can still be withdrawn");
studio.nh.result = { applied: true };
check(["who", "role", "pay", "sched", "docs", "welcome", "check"].every(key => studio.status(key).state === "done"),
    "all seven steps are complete once added");
const { StepCheck } = await load("@pb_new_hire/js/step_check", [util]);
const review = new StepCheck();
review.nh = { draft: { clock_on: false, late_group: "worker" }, sched: { late_groups: true } };
check(review.schedRow.s === "No need to clock in or out · Worker rules apply for lateness and overtime", "worker without a clock");
review.nh.draft.late_group = "manager";
check(review.schedRow.s.includes("Manager rules"), "manager rules");
const { StepPay } = await load("@pb_new_hire/js/step_pay", [util]);
const builder = new StepPay.components.PayBuilder();
builder.a = { scheme: { name: "Demo" }, month_label: "tháng 12 2026" };
check(builder.byline === "Demo · tháng 12 2026", "the month name stands on its own");
const { RecordPanel } = await load("@pb_new_hire/js/record_panel", [util]);
const panel = new RecordPanel({ api: { exampleReady: true } });
panel.nh = { step: "pay", example: { ok: true, scheme_id: 1, notes: ["First pay"], currency: {} },
    payAnswer: { scheme: { id: 1 }, state: "ok" } };
check(!panel.slip.notes.length, "the same example notes appear only under the pay figures in step 3");
panel.nh.payAnswer = null;
check(panel.slip.notes[0] === "First pay", "the example keeps its advice without a pay answer");
panel.nh.step = "check";
check(panel.slip.notes[0] === "First pay", "the advice is available when reviewing");
summary();
