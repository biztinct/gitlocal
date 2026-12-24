/** @odoo-module **/
import { describe, expect, test } from "@odoo/hoot";
import { animationFrame } from "@odoo/hoot-mock";
import { contains, mountWithCleanup, onRpc } from "@web/../tests/web_test_helpers";
import { defineMailModels } from "@mail/../tests/mail_test_helpers";
import { approvalChoice, limitHelp } from "@pb_client_setup/answers_page";
import { SetupReview } from "@pb_client_setup/review";

describe.current.tags("desktop");
defineMailModels();

function draft(id = 1, values = {}) {
    return {
        id, revision: 1, kind: "draft", pack: "leave_approval", question_name: `Sample question ${id}`,
        name: `Sample setting ${id}`, summary: "Sample summary", text: "Sample answer",
        link: { label: "Settings", action: false }, value: { steps: [] },
        before_lines: [["Approval", "Before"]], after_lines: [["Approval", "After"]],
        confirmations: [], ...values,
    };
}

function review(rows, values = {}) {
    return { company: "Sample company", journey: { steps: [] }, admin: true, live: false,
        skipped: [], token: "sample", rows, ...values };
}

async function openReview(rows) {
    onRpc("pb.cs.plan", "review_settings", () => review(rows));
    const component = await mountWithCleanup(SetupReview);
    await animationFrame();
    return component;
}

const check = () => contains(".cs-draft-row button:contains('Check draft')").click();
const control = (label) => contains(`.cs-draft-check button:contains('${label}')`);

test("a batch summary and failed row are visible after saving", async () => {
    const rows = [draft(1), draft(2)];
    const ui = await openReview(rows);
    ui.orm = { call: async () => review([
        draft(1, { kind: "updated" }), draft(2, { save_failed: true, issue: "Check the shift." }),
    ], { batch_summary: { saved: 1, not_saved: 1 } }) };
    await contains("button:contains('Select all settings and drafts')").click();
    await contains(".cs-stats button:contains('Save the ones I ticked to settings')").click();
    expect(".cs-review [role=status]").toHaveText("1 saved, 1 not saved");
    expect(".cs-draft-row").toHaveText(/Check the shift\..*Could not save/s);
});

test("blocked drafts do not hide Start the checks", async () => {
    const ui = await openReview([draft(1, { kind: "updated" }), draft(2, { blocked: "Finish the route." })]);
    expect("a:contains('Start the checks')").toHaveCount(1);
    ui.state.data = review([draft(1, { kind: "updated" }), draft(2)]);
    await animationFrame();
    expect("a:contains('Start the checks')").toHaveCount(0);
});

test("each warning must be ticked before the individual save", async () => {
    const row = draft(1, { confirmations: [
        { code: "single_person", message: "First warning" }, { code: "independence_off", message: "Second warning" },
    ] });
    const ui = await openReview([row]);
    await check();
    expect(".cs-ack").toHaveCount(2);
    expect(".cs-draft-check button:contains('Confirm and save to settings')").toHaveAttribute("aria-disabled", "true");
    expect(".cs-tick-help").toHaveText("Tick the boxes above first.");
    expect(".cs-draft-check button:contains('Confirm and save to settings')").toBeDisabled();
    await contains(".cs-ack:contains('First warning') input").click();
    expect(".cs-draft-check button:contains('Confirm and save to settings')").toBeDisabled();
    await contains(".cs-ack:contains('Second warning') input").click();
    expect(".cs-tick-help").toHaveCount(0);
    expect(".cs-draft-check button:contains('Confirm and save to settings')").toHaveAttribute("aria-disabled", "false");
    ui.orm = { call: async (_model, _method, args) => {
        expect(args[3]).toEqual({ confirm: ["single_person", "independence_off"] });
        return review([draft(1, { kind: "updated" })]);
    } };
    await control("Confirm and save to settings").click();
    expect(".cs-draft-check").toHaveText(/Saved in settings/);
});

test("example and failed-save errors are shown and focused in the check view", async () => {
    const row = draft();
    const ui = await openReview([row]);
    await check();
    ui.orm = { call: async (_model, method) => {
        if (method === "review_example") throw { data: { name: "odoo.exceptions.UserError", message: "Check the example." } };
        return review([draft(1, { save_failed: true, issue: "Check the setting." })]);
    } };
    await control("Run it").click();
    expect(".cs-example-review [role=alert]").toHaveText("Check the example.");
    expect(".cs-example-review [role=alert]").toBeFocused();
    await control("Confirm and save to settings").click();
    expect(".cs-draft-check > [role=alert]").toHaveText("Check the setting.");
    expect(".cs-draft-check > [role=alert]").toBeFocused();
});

test("legacy leave has a titled comparison and only quotes current client words", async () => {
    const row = draft(1, {
        before_lines: [["Approval paths", "Each kind decides."]],
        after_lines: [["Approval paths", "Turned on"]], words: "",
    });
    const ui = await openReview([row]);
    await check();
    expect(".cs-draft-line").toHaveCount(1);
    expect(".cs-draft-line > b").toHaveText("Approval paths");
    expect(".cs-draft-line").toHaveText(/Before.*Each kind decides.*After.*Turned on/s);
    expect(".cs-draft-check h3:contains('What the client said')").toHaveCount(0);
    ui.state.data.rows[0].words = "The manager approves.";
    await animationFrame();
    expect(".cs-draft-check").toHaveText(/What the client said.*The manager approves\./s);
});

test("an undo refusal is shown and focused beside its controls", async () => {
    const ui = await openReview([draft(1, { kind: "updated", can_undo: true, undo_available: true })]);
    await contains("button:contains('View saved answer')").click();
    ui.orm = { call: async () => { throw { data: { name: "odoo.exceptions.UserError", message: "The setting has changed." } }; } };
    await control("Undo this change").click();
    expect(".cs-draft-check > [role=alert]").toHaveText("The setting has changed.");
    expect(".cs-draft-check > [role=alert]").toBeFocused();
});

test("review tab title matches the heading without renaming the action", async () => {
    const ui = await openReview([draft()]);
    expect(ui.title.getParts().action).toBe("Settings from the set-up");
    expect(".cs-review .pbgs-crumb").toHaveText(/Settings from the set-up/);
});

test("restricted settings do not offer a door or expose model names", async () => {
    const ui = await openReview([draft(1, { blocked: "You need Attendance manager access.", link: { label: "Workforce", action: false } })]);
    await check();
    expect(".cs-draft-check button:contains('Open in settings')").toHaveCount(0);
    expect(".cs-draft-check button:contains('Confirm and save to settings')").toHaveCount(0);
    expect(ui.errorText({ data: { name: "odoo.exceptions.AccessError", message: "Shift Template (hr.shift.template) records" } })).toBe("Ask someone who can change this setting to check it.");
});

test("save, immediate undo and resave each use the returned token", async () => {
    const ui = await openReview([draft()]);
    await check();
    const actions = ["apply", "undo", "apply"];
    const tokens = ["sample", "saved", "undone", "resaved"];
    let index = 0;
    ui.orm = { call: async (_model, method, args) => {
        expect(method).toBe("change_review");
        expect(args.slice(0, 3)).toEqual([tokens[index], actions[index], 1]);
        const kind = actions[index++] === "apply" ? "updated" : "draft";
        return review([draft(1, { kind, can_undo: kind === "updated", current_text: "New value", current_lines: [["Approval", "New value"]] })], { token: tokens[index] });
    } };
    await control("Confirm and save to settings").click();
    expect(".cs-draft-check").toHaveText(/In settings now.*New value.*Before this change.*Before/s);
    await control("Undo this change").click();
    await control("Confirm and save to settings").click();
    expect(index).toBe(3);
    expect(ui.state.data.token).toBe("resaved");
});

test("leave allowance shows only changed cells and its acknowledgement before saving", async () => {
    const row = draft(1, {
        pack: "leave_allowance",
        value: { kinds: [{ id: 21, days_per_year: 12 }] },
        before_lines: [["Sample annual leave", "Days each year · 10"]],
        after_lines: [["Sample annual leave", "Days each year · 12"]],
        change_cells: [{ id: 21, name: "Sample annual leave",
            cells: [{ label: "Days each year", before: "10", after: "12" }] }],
        change_notes: [["Sample annual leave", "First month · This month (December 2026)"]],
        confirmations: [{ code: "leave_build_up", message: "Days will be added nightly." }],
    });
    await openReview([row]);
    await check();
    expect(".cs-leave-review-cell").toHaveCount(1);
    expect(".cs-leave-review-cell").toHaveText(/Days each year.*Before.*10.*After.*12/s);
    expect(".cs-draft-check").toHaveText(/First month.*December 2026/s);
    expect(".cs-draft-check button:contains('Confirm and save to settings')").toBeDisabled();
    await contains(".cs-ack input").click();
    expect(".cs-draft-check button:contains('Confirm and save to settings')").not.toBeDisabled();
});

test("changed leave cells retain document and long-service notes before saving", async () => {
    const reminder = "This reminds the person. It does not stop the request.";
    const steps = "Only the highest number of extra days reached applies. The steps do not add up.";
    const row = draft(1, {
        pack: "leave_document",
        change_cells: [{ id: 21, name: "Sample annual leave",
            cells: [{ label: "A document is needed", before: "No", after: "Yes" }] }],
        change_notes: [["", reminder], ["", steps]],
    });
    await openReview([row]);
    await check();
    expect(".cs-leave-review-cell").toHaveCount(1);
    expect(".cs-draft-check").toHaveText(new RegExp(reminder.replaceAll(".", "\\.")));
    expect(".cs-draft-check").toHaveText(new RegExp(steps.replaceAll(".", "\\.")));
    expect(".cs-draft-check button:contains('Confirm and save to settings')").not.toBeDisabled();
});

test("leave kinds show undo notes outside change cards and the read-back banner stacks its lines", async () => {
    const note = "Undo leaves new kinds switched off. It does not remove them.";
    const row = draft(1, {
        pack: "leave_kinds",
        before_lines: [["Sample leave", "Not added yet"]],
        after_lines: [["Sample leave", "Switched off"], ["", note]],
        comparison_after_lines: [["Sample leave", "Switched off"]],
        change_notes: [["", note]],
    });
    const ui = await openReview([row]);
    await check();
    expect(".cs-draft-line").toHaveCount(1);
    expect(".cs-review-notes").toHaveText(note);
    expect(".cs-draft-line").not.toHaveText(/Undo leaves/);
    ui.orm = { call: async () => review([{
        ...row, kind: "updated", current_lines: [["Sample leave", "Switched off"]],
        read_back: row.after_lines, saved_at: "24 December 2026",
    }]) };
    await control("Confirm and save to settings").click();
    expect(".cs-read-back > .pbgs-hint-t").toHaveCount(1);
    expect(".cs-read-back > .pbgs-hint-t p").toHaveCount(1);
    expect(".cs-read-back").toHaveText(/Saved and read back.*Sample leave.*Switched off/s);
});

test("kept requests collapse into a single line and Later stays separate", async () => {
    const ui = await openReview([]);
    ui.state.data.later = [
        {id: 1, name: "First request", kept_route: true}, {id: 2, name: "Second request", kept_route: true},
        {id: 3, name: "Payday", reason: "After pay set-up"},
    ];
    await animationFrame();
    expect(".cs-kept summary").toHaveText("2 requests: no change");
    expect(".cs-kept[open]").toHaveCount(0);
    expect(".cs-review").toHaveText(/After pay set-up/);
    await contains(".cs-kept summary").click();
    expect(".cs-kept[open] li").toHaveCount(2);
    expect(".cs-draft-row").toHaveCount(0);
});

test("shared tick follows only the exact single-person warning, with separate saves", async () => {
    const single = {code: "single_person", message: "Only one person signs this off."};
    const route = (id, confirmations, extra = {}) => draft(id, {pack: "approval_route", confirmations, ...extra});
    const rows = [route(1, [single]), route(2, [single, {code: "waiting", message: "Waiting requests"}]),
        route(3, [{code: "replace", message: single.message}]), route(4, [single], {money: true}),
        route(5, [{...single, message: "A different warning"}]), route(6, [single], {blocked: "Choose a holder"})];
    const ui = await openReview(rows);
    await ui.checkDraft(rows[0]);
    await animationFrame();
    await contains(".cs-shared summary").click();
    expect(".cs-shared li").toHaveCount(2);
    await contains(".cs-shared button").click();
    expect(".cs-ack input").toBeChecked();
    expect(ui.confirmationsIncomplete(rows[1])).toBe(true);
    await ui.checkDraft(rows[1]);
    await animationFrame();
    expect(".cs-ack:contains('Only one') input").toBeChecked();
    expect(".cs-ack:contains('Waiting') input").not.toBeChecked();
    expect(".cs-draft-check button:contains('Confirm and save')").toBeDisabled();
    for (const item of rows.slice(2)) expect(ui.confirmationsIncomplete(item)).toBe(true);
    expect(ui.confirmationsIncomplete({...rows[0], revision: 2})).toBe(true);
    expect(ui.state.checked).toEqual([]);
    await contains(".cs-ack:contains('Waiting') input").click();
    ui.orm = {call: async (_model, _method, args) => {
        expect(args.slice(1)).toEqual(["apply", 2, {confirm: ["single_person", "waiting"]}]);
        return review(rows.filter(row => row.id !== 2));
    }};
    await control("Confirm and save to settings").click();
    expect(ui.confirmationsIncomplete(rows[0])).toBe(false);
});

test("an administrator resolves a typed name without publishing the draft", async () => {
    const row = draft(1, {pack: "approval_route", blocked: "Choose them here.",
        people_to_choose: [{name: "Sample reviewer", index: 1}], person_choices: [{id: 12, name: "Sample reviewer"}]});
    const ui = await openReview([row]);
    await check();
    expect(".cs-match").toHaveText(/Sample reviewer/);
    await contains(".cs-match select").select("12");
    ui.orm = {call: async (_model, _method, args) => {
        expect(args.slice(1)).toEqual(["resolve_people", 1, [12]]);
        return review([draft(1, {pack: "approval_route"})]);
    }};
    await control("Use these people in the draft").click();
    expect(".cs-match").toHaveCount(0);
    expect(".cs-draft-check").toHaveText(/Confirm and save to settings/);
});

test("a new limit stays in the same Before and After comparison", async () => {
    const before = "Their manager approves.";
    const after = before + " If the amount is more than 2,000,000 VND, then the country director approves.";
    await openReview([draft(1, {
        pack: "approval_route", before_lines: [["", before]], comparison_after_lines: [["", after]],
    })]);
    await check();
    expect(".cs-draft-check .cs-draft-line").toHaveCount(1);
    expect(".cs-draft-line.cs-draft-changed .cs-sentence").toHaveCount(2);
    expect(".cs-draft-line > div:first-of-type .cs-sentence").toHaveText(before);
    expect(".cs-draft-line > div:last-of-type .cs-sentence").toHaveText(after);
});

test("a missing holder opens its review row and undo is explained before saving", async () => {
    const route = draft(1, {pack: "approval_route", holders_question: 33, blocked: "Choose a holder."});
    const holders = draft(2, {pack: "approval_holders", question: 33});
    const undo = "Undo puts the old steps back for new requests.";
    const ready = draft(3, {pack: "approval_route", change_notes: [["", undo]]});
    const ui = await openReview([route, holders, ready]);
    await ui.checkDraft(route);
    await animationFrame();
    await control("Check who holds this responsibility").click();
    expect(ui.state.selected).toBe(2);
    await ui.checkDraft(ready);
    await animationFrame();
    expect(".cs-review-notes").toHaveText(undo);
    expect(".cs-draft-check button:contains('Confirm and save')").toBeEnabled();
    expect(".cs-read-back").toHaveCount(0);
});

test("ready-made choices follow the actual steps on edit and reopen", () => {
    const options = {who: {manager: "Their manager"}, roles: {hr_lead: {label: "HR lead"}}};
    const value = {mode: "steps", steps: [{who: "manager"}]};
    expect(approvalChoice(value, options)).toBe("manager");
    expect(approvalChoice(value, {...options, money: true})).toBe("steps");
    value.steps.push({who: "role", role: "hr_lead"});
    expect(approvalChoice(structuredClone(value), options)).toBe("hr");
    expect(approvalChoice({...value, limit: {}}, options)).toBe("steps");
    value.steps[1].role = "finance";
    expect(approvalChoice(value, options)).toBe("steps");
});

test("limits wait for a number and include the current unit and grouping", () => {
    const text = "More than %(limit)s means %(next)s and up.";
    const help = (raw, unit) => limitHelp(text, raw, {unit}, "en-US");
    expect(help("", "VND")).toBe("");
    expect(help("5000000", "VND")).toBe("More than 5,000,000 VND means 5,000,001 VND and up.");
    for (const unit of ["hours", "days", "people"]) {
        expect(help("0", unit)).toBe("More than 0 " + unit + " means 1 " + unit + " and up.");
    }
});

test("holder undo explains the required tick and has no empty example", async () => {
    await openReview([draft(1, {kind: "updated", pack: "approval_holders", can_undo: true,
        confirmations: [{code: "waiting", message: "Requests already waiting can move to these people straight away."}]})]);
    await contains("button:contains('View saved answer')").click();
    const undo = ".cs-draft-check button:contains('Undo this change')";
    expect(undo).toBeDisabled();
    expect(undo).toHaveAttribute("aria-disabled", "true");
    expect(".cs-tick-help").toHaveText("Tick the box above first.");
    expect(".cs-example-review").toHaveCount(0);
    await contains(".cs-ack input").click();
    expect(undo).toHaveAttribute("aria-disabled", "false");
    expect(".cs-tick-help").toHaveCount(0);
});

test("cover drafts have no example", async () => {
    await openReview([draft(1, {pack: "approval_cover"})]);
    await check();
    expect(".cs-example-review").toHaveCount(0);
});
