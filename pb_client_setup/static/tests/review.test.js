/** @odoo-module **/
import { describe, expect, getFixture, test } from "@odoo/hoot";
import { animationFrame } from "@odoo/hoot-mock";
import { allowTranslations, contains, mountWithCleanup, onRpc } from "@web/../tests/web_test_helpers";
import { defineMailModels } from "@mail/../tests/mail_test_helpers";
import { approvalChoice, companyControl, keepListPlace, limitHelp, moneyPreview, setupControl, timeControl, updateAnswerStatus, watchSecretHint } from "@pb_client_setup/answers_page";
import { SetupPlan } from "@pb_client_setup/plan";
import { SetupReview } from "@pb_client_setup/review";

describe.current.tags("desktop");
defineMailModels();

test("old list positions count topics only, even with nested folds", () => {
    const list = document.createElement("nav");
    list.style.cssText = "width:120px;height:40px;overflow:auto";
    list.innerHTML = `
        <details data-list-key="topic-4"><summary>First</summary>
            <details data-list-key="wait-4"><summary>Can wait</summary></details>
        </details>
        <details data-list-key="topic-9"><summary>Second</summary>
            <div style="height:240px;width:360px">Questions</div>
        </details>`;
    getFixture().append(list);
    let saved = {top: 68, left: 17, open: [1]};
    const remember = keepListPlace(list, "list", {
        getItem: () => JSON.stringify(saved),
        setItem: (_, value) => { saved = JSON.parse(value); },
    });
    expect([...list.querySelectorAll("details")].map(d => d.open)).toEqual([false, false, true]);
    expect(list.scrollTop).toBe(68);
    expect(list.scrollLeft).toBe(17);
    remember();
    expect(saved.open).toEqual(["topic-9"]);
});

test("list navigation survives a browser that blocks session storage", () => {
    const list = document.createElement("nav");
    list.innerHTML = '<details open data-list-key="topic-1"><summary>First</summary></details>';
    const previous = Object.getOwnPropertyDescriptor(window, "sessionStorage");
    try {
        Object.defineProperty(window, "sessionStorage", {
            configurable: true, get() { throw new DOMException("Blocked", "SecurityError"); },
        });
        const remember = keepListPlace(list, "list");
        remember();
        expect(list.firstElementChild.open).toBe(true);
    } finally {
        if (previous) Object.defineProperty(window, "sessionStorage", previous);
        else delete window.sessionStorage;
    }
});

test("the Plan headline follows the welcome counts", async () => {
    onRpc("pb.cs.plan", "read_plan", () => ({
        company: "Sample company", journey: { steps: [] }, mode: "client", people: [],
        total: 3, can_wait: 2, topics: [],
    }));
    const plan = await mountWithCleanup(SetupPlan);
    expect(".cs-plan aside h2").toHaveText("About 3 questions · 2 can wait");
    plan.state.plan.can_wait = 0;
    await animationFrame();
    expect(".cs-plan aside h2").toHaveText("About 3 questions");
    plan.state.plan.total = 1;
    await animationFrame();
    expect(".cs-plan aside h2").toHaveText("1 question");
});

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

test("a saved draft moves to Your answers and updates Keep all without reloading", () => {
    const page = document.createElement("div");
    page.innerHTML = `
        <div data-band-key="usual" data-own-title="Your answers"></div>
        <button data-usual-all="8">Keep all usual choices (3)</button>
        <a data-offered="2"></a><a data-offered="1">Edited</a>
        <dialog data-usual-topic="8">
            <div data-usual-id="1"></div><div data-usual-id="2"></div><div data-usual-id="3"></div>
            <button data-usual-confirm>Keep all 3</button>
        </dialog>
        <button data-usual-restore></button>`;
    updateAnswerStatus(page, "1", { usual_kept: false, restore_usual: "new" }, "pack_edit");
    expect(page.querySelector("[data-usual-all]").textContent).toBe("Keep all usual choices (2)");
    expect(page.querySelector("[data-usual-confirm]").textContent).toBe("Keep all 2");
    expect(page.querySelector("[data-usual-restore]").dataset.token).toBe("new");
    expect(page.querySelector('[data-band-key="own"] + a').textContent).toBe("Edited");
    updateAnswerStatus(page, "1", { usual_kept: false, restore_usual: false }, "pack_confirm");
    expect(page.querySelector("[data-usual-restore]").hidden).toBe(true);
    expect(page.querySelectorAll("[data-usual-id]").length).toBe(2);
});

test("a different answer clears the previous keep result", () => {
    const page = document.createElement("div");
    page.innerHTML = '<main><p data-usual-result>Kept 1 usual choice.</p><div data-usual-kept></div></main>';
    updateAnswerStatus(page, "1", { usual_kept: false }, "save");
    expect(page.querySelector("[data-usual-result]").hidden).toBe(true);
    expect(page.textContent).toBe("");
    expect(page.querySelector("[data-usual-kept]")).toBe(null);
});

test("a saved file edit updates the line, actions, list and topic together", () => {
    const page = document.createElement("div");
    page.innerHTML = `
        <details data-list-key="topic-1"><summary><small data-topic-count="8">2 questions</small></summary>
          <small data-status-id="1" data-topic-id="8" data-open-count="2 questions"
                 data-checked-count="1 of 2 answered">Filled, please check</small>
        </details>
        <span data-start-pending>From your People file · not checked yet</span>
        <span data-start-checked hidden>From your People file · checked</span>
        <button data-start-check>Looks right</button><button data-action="start_empty">Start empty instead</button>`;
    updateAnswerStatus(page, "1", { start_unchecked: false, status: "Answered", state: "answered" });
    expect(page.querySelector("[data-start-checked]").hidden).toBe(false);
    expect(page.querySelector("[data-start-pending], button")).toBe(null);
    expect(page.querySelector("[data-status-id]").textContent).toBe("Answered");
    expect(page.querySelector("summary small").textContent).toBe("1 of 2 answered");
    updateAnswerStatus(page, "1", { start_unchecked: false, status: "Not answered", state: "open" });
    expect(page.querySelector("summary small").textContent).toBe("2 questions");
});

test("starting empty drops the file controls without counting an answer", () => {
    const page = document.createElement("div");
    page.innerHTML = `
        <small data-topic-count="8">2 questions</small>
        <small data-status-id="1" data-topic-id="8" data-open-count="2 questions"
               data-checked-count="1 of 2 answered">Filled, please check</small>
        <div data-start-source><span data-start-pending>Not checked yet</span><span data-start-checked hidden></span>
        <button data-start-guided>Looks right</button><button data-action="start_empty">Start empty instead</button></div>`;
    updateAnswerStatus(page, "1", { start_unchecked: false, status: "Not answered", state: "open" }, "start_empty");
    expect(page.querySelector("[data-start-source], button")).toBe(null);
    expect(page.querySelector("[data-status-id]").textContent).toBe("Not answered");
    expect(page.querySelector("[data-topic-count]").textContent).toBe("2 questions");
});

test("Configure names unchecked guided files and keeps the removal result", async () => {
    const source = "Calendar.xlsx · From the client's Calendar file — the client has not checked this.";
    const uploads = [{ id: 3, name: "Staff.xlsx", status: "Removed", removed_by: "Ari",
        removed_at: "1 Jan 2027, 7:06 pm", result: "Removed: 6 people, 5 departments" }];
    onRpc("pb.cs.plan", "review_settings", () => review([draft(2, { needs_confirmation: true, source })], { uploads }));
    await mountWithCleanup(SetupReview);
    await animationFrame();
    expect(".cs-draft-row small").toHaveText(source);
    expect(".cs-start-review [role=status]").toHaveText(uploads[0].result);
    expect(".cs-start-review").toHaveText(/Removed by Ari · 1 Jan 2027, 7:06 pm/);
});

test("Configure opens quietly with a Start pack and selectable settings", async () => {
    const uploads = [{ id: 1, name: "People.xlsx", url: "/client-setup/start/file?item=1", status: "Ready to confirm" }];
    onRpc("pb.cs.plan", "review_settings", () => review([draft(1, { kind: "set", pack: false })], { uploads }));
    const ui = await mountWithCleanup(SetupReview);
    await animationFrame();
    expect(".cs-start-review").toHaveText(/People.xlsx/);
    expect(ui.selectable.length).toBe(1);
    expect(ui.state.checked).toEqual([]);
    expect(".cs-stats-actions button:disabled").toHaveCount(1);
    expect(getFixture().textContent.includes("Select at least one answer first.")).toBe(false);
});

test("file answers use individual acceptance and saving, never group selection", async () => {
    const row = draft(1, {pack: false, individual_only: true, fields: [], choices: [],
        source: "From the client's file Policies.pdf — the client has not checked this"});
    const other = draft(2, {kind: "set", pack: false});
    const actions = [];
    onRpc("pb.cs.plan", "change_review", ({args}) => {
        actions.push(args.slice(1, 3));
        return review([{...row, kind: args[1] === "accept" ? "set" : "updated"}, other]);
    });
    const ui = await openReview([row, other]);
    expect(".cs-settings-table").toHaveText(/Policies.pdf/);
    await contains(".cs-table button:contains('Check the draft')").click();
    await contains(".cs-review-edit button:contains('Accept')").click();
    expect(ui.selectable.map(item => item.id)).toEqual([2]);
    expect(".cs-table input[type=checkbox]").toHaveCount(1);
    await contains(".cs-table button:contains('Save this setting')").click();
    expect(actions).toEqual([["accept", 1], ["apply", 1]]);
    expect(".cs-settings-table").toHaveText(/Setting updated/);
});

test("settings and tasks show each imported source sentence once", async () => {
    const source = "From the client's file Answers.xlsx — the client has not checked this";
    await openReview([draft(1, {pack: false, individual_only: true, source}),
        draft(2, {kind: "todo", pack: false, individual_only: true, source, todo: "new"})]);
    const notes = [...getFixture().querySelectorAll(".cs-table small")].filter(el => el.textContent.includes("Answers.xlsx"));
    expect(notes.map(el => el.textContent)).toEqual([source, source]);
});

test("saved and pending plain corrections keep their labels and cannot be saved again", async () => {
    await openReview([draft(1, {pack: false, kind: "updated", corrected: true}),
        draft(2, {pack: false, kind: "pending", corrected: true, request: 12})]);
    expect(".cs-table small:contains('Your correction')").toHaveCount(2);
    expect(".cs-table button:contains('Waiting for approval')").toHaveCount(1);
    expect(".cs-table button:contains('Save this setting')").toHaveCount(0);
    expect(".cs-table button:contains('Check the draft')").toHaveCount(0);
});

test("a kept answer puts notes with the earlier correction outside the status", async () => {
    await openReview([draft(1, {pack: false, kind: "manual", kept_notice: true, read_only: true,
        text: "Check again next year", blocked: "No change", earlier_correction: "Earlier approver"})]);
    expect(".cs-table .pbgs-chip").toHaveText("No change");
    expect(".cs-table td:nth-child(2):contains('Earlier approver')").toHaveText(/Check again next year/);
});

test("a failed accepted answer can still be checked", async () => {
    await openReview([draft(1, {kind: "set", pack: false, issue: "Check the choice.", save_failed: true,
        fields: [], choices: [], value: {}})]);
    await contains(".cs-table button:contains('Check the draft')").click();
    expect(".cs-review-edit").toHaveCount(1);
});

test("a note that needs an HR manager has no draft action", async () => {
    const reason = "Ask an HR manager to check the daily travel allowance.";
    await openReview([draft(1, {kind: "manual", pack: false, blocked: reason, read_only: true, issue: ""})]);
    expect(".cs-settings-table").toHaveText(/Ask an HR manager/);
    expect(".cs-table button:contains('Check the draft')").toHaveCount(0);
});

test("refused pay answers have no group tick and show a labelled comparison", async () => {
    const rows = ["payday", "pay_closing_day", "other_name_account"].map((pack, index) =>
        draft(index + 1, {pack, read_only: true, blocked: "Ask a payroll manager.", before_lines: [],
            after_lines: [["", "Submitted answer"]]}));
    const ui = await openReview(rows);
    expect(".cs-draft-row input").toHaveCount(0);
    expect(ui.selectable.length).toBe(0);
    await check();
    expect(".cs-draft-line b").toHaveText(rows[0].name);
    expect(".cs-draft-line small:first-child").toHaveCount(2);
    expect(".cs-draft-line").toHaveText(/Before/);
});

test("pay tables show a count in the row and full dates with their source in the panel", async () => {
    const ui = await openReview([draft(1, {pack: "pay_month_dates", short_summary: "12 months",
        summary: "Full list", read_only: true, payday_note: "These dates follow the payday rule of Office."})]);
    expect(".cs-draft-row p").toHaveText("12 months");
    await check();
    expect(".cs-draft-check").toHaveText(/Full list/);
    expect(".cs-draft-check").toHaveText(/payday rule of Office/);
    ui.state.data.batch_summary = {saved: 0, not_saved: 2};
    ui.state.data.rows = [1, 2].map(id => draft(id, {batch_reason: "Confirm first", confirmations: [{message: "Confirm first"}]}));
    expect(ui.batchLabel).toBe("0 saved, 2 not saved · 2 need your tick first.");
});

test("saved pay dates repeat only when the current dates differ", () => {
    const saved = [["January 2027", "25 Jan 2027"], ["February 2027", "25 Feb 2027"]];
    const row = {pack: "pay_month_dates", current_lines: saved, read_back: saved};
    const lines = () => SetupReview.prototype.readBackLines(row);
    expect(lines()).toEqual([]);
    row.current_lines = [saved[0], ["February 2027", "26 Feb 2027"]];
    expect(lines()).toEqual([saved[1]]);
});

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
    expect(".cs-draft-check button:contains('Confirm and save to settings')").not.toBeEnabled();
    await contains(".cs-ack:contains('First warning') input").click();
    expect(".cs-draft-check button:contains('Confirm and save to settings')").not.toBeEnabled();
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

test("an earlier answer has its own panel and can be sent back", async () => {
    await openReview([draft(1, {pack: "company_details", read_only: true, blocked: "Earlier answer",
        earlier_answer: true, earlier_title: "Original contact", client_text: "Old phone",
        correction: "New phone", can_send_back: true, before_lines: [], after_lines: []})]);
    await check();
    expect(".cs-draft-check").toHaveText(/Original contact.*What the client said.*Old phone.*Your correction.*New phone/s);
    expect(".cs-draft-line").toHaveCount(0);
    expect(".cs-draft-check button:contains('Send back to the client')").toHaveCount(1);
    expect(".cs-draft-check button:contains('Confirm and save')").toHaveCount(0);
});

test("a restricted reviewer sees who supplied each answer", async () => {
    await openReview([draft(1, {pack: "pay_change_alert", read_only: true, blocked: "Ask a manager.",
        client_text: "Over 20%", correction: "Over 10%", summary: "Over 10%"})]);
    await check();
    expect(".cs-draft-check").toHaveText(/What the client said.*Over 20%.*Your correction.*Over 10%/s);
    expect(".cs-draft-check button:contains('Confirm and save')").toHaveCount(0);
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

test("a recorded match has no undo notice even if the setting later changes", async () => {
    await openReview([draft(1, {kind: "updated", pack: "payday", matched_at_review: true,
        calendar_changed: true, issue: "Changed since this answer", already: false, can_undo: false, undo_available: false,
        current_lines: [["Payday", "Last working day"]]})]);
    await contains("button:contains('View saved answer')").click();
    expect(".cs-draft-check").toHaveText(/Last working day/);
    expect(".cs-draft-check").toHaveText(/Changed since this answer/);
    expect(".cs-draft-check").not.toHaveText(/undo|undone/i);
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
    expect(".cs-draft-check button:contains('Confirm and save to settings')").not.toBeEnabled();
    await contains(".cs-ack input").click();
    expect(".cs-draft-check button:contains('Confirm and save to settings')").toBeEnabled();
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
    expect(".cs-draft-check button:contains('Confirm and save to settings')").toBeEnabled();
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
    expect(".cs-draft-check button:contains('Confirm and save')").not.toBeEnabled();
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
    expect(undo).not.toBeEnabled();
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

test("time review compares repeated group lines, previews and waits for the warning", async () => {
    const row = draft(1, {pack: "overtime_rules", value: {rules: {}},
        before_lines: [["Workshop", "Each minute"], ["Workshop", "30 minutes"]],
        after_lines: [["Workshop", "Each minute"], ["Workshop", "15 minutes"]],
        example_fields: [{key: "extra", type: "number", label: "Extra minutes", default: 45}],
        confirmations: [{code: "past", message: "Check finished shifts again."}]});
    const ui = await openReview([row]);
    await check();
    expect(".cs-time-review .cs-leave-row").toHaveCount(2);
    expect(".cs-time-review .cs-draft-changed").toHaveText(/30 minutes.*15 minutes/s);
    await control("As it is now").click();
    expect(".cs-time-review").not.toHaveText(/15 minutes/);
    await control("With the draft").click();
    ui.orm = {call: async (_model, method, args) => {
        expect(method).toBe("review_example");
        expect(args[2]).toEqual({extra: 45});
        return {text: "45 minutes of overtime"};
    }};
    await control("Run it").click();
    expect(".cs-example-review [role=status]").toHaveText("45 minutes of overtime");
    const save = ".cs-draft-check button:contains('Confirm and save to settings')";
    expect(save).not.toBeEnabled();
    expect(".cs-tick-help").toHaveText("Tick the box above first.");
    await contains(".cs-ack input").click();
    expect(save).toBeEnabled();
    expect(".cs-tick-help").toHaveCount(0);
});

test("working weeks match employees instead of asking for approvers", async () => {
    await openReview([draft(1, {pack: "week_people", blocked: "Check the names.",
        people_to_choose: [{index: 0, name: "Alex"}],
        person_choices: [{id: 31, name: "Alex", title: "Packing"}]})]);
    await check();
    expect(".cs-match").toHaveText(/Which employee do you mean\?/);
    expect(".cs-match").not.toHaveText(/Who should approve/);
    expect(".cs-match option[value='31']").toHaveText("Alex · Packing");
    expect(".cs-draft-check button:contains('Confirm and save to settings')").toHaveCount(0);
});

test("a restricted roster row explains access and cannot be selected or sent back", async () => {
    await openReview([draft(1, {pack: "days_off", read_only: true, blocked: "Ask an attendance manager."})]);
    expect(".cs-draft-row input").toHaveCount(0);
    await check();
    expect(".cs-draft-check").toHaveText(/Ask an attendance manager/);
    expect(".cs-draft-check").toHaveText(/Sample summary/);
    expect(".cs-time-review").toHaveCount(0);
    expect(".cs-draft-check button:contains('Send back')").toHaveCount(0);
});

test("a matched employee can be picked again before save", async () => {
    onRpc("pb.cs.plan", "change_review", ({args}) => {
        expect(args.slice(1)).toEqual(["rematch_people", 1, null]);
        return review([draft(1, {pack: "week_people", blocked: "Check the names.",
            people_to_choose: [{index: 0, name: "Alex"}]})]);
    });
    await openReview([draft(1, {pack: "week_people", can_rematch: true})]);
    await check();
    await control("Choose the people again").click();
    expect(".cs-match").toHaveText(/Choose one employee for each name first/);
    expect(".cs-match button:contains('Use these people')").not.toBeEnabled();
});

test("time notes are outside the settings comparison", async () => {
    const limits = [["Daily limit", "3"]];
    await openReview([draft(1, {pack: "ot_limits", before_lines: [["Daily limit", "2"]],
        after_lines: [...limits, ["", "Undo restores the limits."]], comparison_after_lines: limits,
        change_notes: [["", "Undo restores the limits."]]})]);
    await check();
    expect(".cs-review-notes").toHaveText("Undo restores the limits.");
    expect(".cs-draft-check .cs-leave-row").toHaveCount(1);
    expect(".cs-draft-check .cs-leave-name strong").toHaveText("Daily limit");
});

test("the night panel shows its specific undo warning once", async () => {
    const warning = "You cannot undo this change here. A new company rate cannot be removed here.";
    await openReview([draft(1, {pack: "rule_night", summary: warning, undo_available: false,
        change_notes: [["", warning]]})]);
    await check();
    expect(".cs-review-notes").toHaveText(warning);
    expect(".cs-draft-check .pbgs-hint--warn:contains('You cannot undo')").toHaveCount(0);
    expect(".cs-draft-row > div > p:contains('You cannot undo')").toHaveCount(0);
});

test("settings links open the correct studio and settings sections", async () => {
    const ui = await openReview([]);
    const actions = [];
    ui.hasWorkforceSettings = () => true;
    ui.action = {doAction: async (action, options) => actions.push([action, options?.additionalContext])};
    for (const pack of ["overtime_rules", "self_service_time", "hours_for_pay", "workforce_menu"]) {
        await ui.open(draft(1, {pack}));
    }
    expect(actions[0][0].tag).toBe("pb_work_rules");
    expect(actions.slice(1)).toEqual([
        ["pb_mission.action_pb_workforce", {pb_shell_lens: "workspace_settings",
            pb_settings_step: "employee_self_service/employee_self_service"}],
        ["pb_settings.action_pb_settings_hub", {pb_lens: "attendance_approvals"}],
        ["pb_workforce_setup.action_setup_studio", {pb_wfs_menu: true}],
    ]);
});

test("expense settings open the selected item in the current tab", async () => {
    const ui = await openReview([]);
    const key = "pbst.ws.expenses.step";
    const previous = window.sessionStorage.getItem(key);
    const action = "pb_expenses_hub.action_pb_expenses_hub";
    const context = {pb_lens: "workspace_settings"};
    const opened = [];
    ui.action = {doAction: async (id, options) => opened.push([id, options, window.sessionStorage.getItem(key)])};
    try {
        for (const [pack, step] of [
            ["claim_payment", "pb_expense_payroll.action_pb_expense_pay_setup"],
            ["claim_over_limit", "pb_expense_payroll.action_pb_expense_pay_setup"],
            ["trip_cost_types", "pb_business_trip.action_pb_trip_expense_category"],
            ["claim_year_limits", "pb_expense_allowance.action_pb_expense_allowance"],
        ]) {
            await ui.open(draft(1, {pack, link: {action, context, expense_step: step}}));
            expect(opened.pop()).toEqual([action, {additionalContext: context}, step]);
        }
    } finally {
        if (previous === null) window.sessionStorage.removeItem(key);
        else window.sessionStorage.setItem(key, previous);
    }
});

test("set-up opens the requested step even when another card was last viewed", async () => {
    const ui = await openReview([]);
    for (const [menu, step] of [
        ["home", "ask_hr/ask_hr"], ["learning", "learning/reminders"],
        ["hiring", "hiring/hiring_setup"], ["talent", "reviews/review_forms"],
    ]) {
        const key = `pbst.ws.${menu}.step`;
        const previous = window.sessionStorage.getItem(key);
        const action = `pb_${menu}_hub.action_pb_${menu}_hub`;
        const context = {pb_lens: "workspace_settings"};
        const opened = [];
        ui.action = {doAction: async (id, opts) => opened.push([id, opts, window.sessionStorage.getItem(key)])};
        try {
            window.sessionStorage.setItem(key, "another/card");
            await ui.open(draft(1, {link: {action, context, settings_menu: menu, settings_step: step}}));
            expect(opened).toEqual([[action, {additionalContext: context}, step]]);
        } finally {
            if (previous === null) window.sessionStorage.removeItem(key);
            else window.sessionStorage.setItem(key, previous);
        }
    }
});

test("self-service stays in main Settings without the Workforce menu", async () => {
    const ui = await openReview([]);
    ui.hasWorkforceSettings = () => false;
    const actions = [];
    ui.action = {doAction: async (action, options) => actions.push([action, options.additionalContext])};
    await ui.open(draft(1, {pack: "self_service_time"}));
    expect(actions).toEqual([["pb_settings.action_pb_settings_hub", {pb_lens: "employee_self_service"}]]);
});

test("missing settings targets show a plain error in the open review", async () => {
    const ui = await openReview([draft()]);
    await check();
    ui.hasWorkforceSettings = () => true;
    const missing = async () => { throw new Error("missing action"); };
    ui.action = {loadAction: missing, doAction: missing};
    for (const pack of ["self_service_time", "overtime_rules", "hours_for_pay", "workforce_menu", "ot_limits"]) {
        ui.state.checkError = "";
        await ui.open(draft(1, {pack}));
        expect(ui.state.checkError).toBe("We could not open that page. Check your access in Settings.");
    }
    await animationFrame();
    expect(".cs-draft-check > [role=alert]").toBeFocused();
});

test("saving and undoing focus the result even when the row moves", async () => {
    onRpc("pb.cs.plan", "change_review", ({args}) => review([draft(1, args[1] === "apply" ?
        {kind: "updated", can_undo: true} : {undone: "This change was undone.", issue: "This change was undone."})]));
    const ui = await openReview([draft()]);
    await check();
    const panel = getFixture().querySelector(".cs-review");
    panel.style.height = "260px";
    panel.style.overflowY = "auto";
    const outer = panel.parentElement;
    for (const action of ["apply", "undo"]) {
        // Let the previous result finish drawing, as a person's next press would.
        await animationFrame();
        panel.scrollTop = 0;
        const outside = [outer.scrollTop, window.scrollY];
        await ui.load(action, 1);
        await animationFrame();
        expect(".cs-review-result").toBeFocused();
        expect([outer.scrollTop, window.scrollY]).toEqual(outside);
        const result = panel.querySelector(".cs-review-result").getBoundingClientRect();
        expect(result.top >= panel.querySelector(".pbgs-top").getBoundingClientRect().bottom).toBe(true);
        expect(result.bottom <= panel.getBoundingClientRect().bottom).toBe(true);
    }
    expect(".cs-review-result .pbgs-hint").toHaveText("This change was undone.");
});

test("a blocked holiday without comparable values has no empty headings", async () => {
    await openReview([draft(1, {pack: "days_off", blocked: "Check the dates.", before_lines: [], after_lines: []})]);
    await check();
    expect(".cs-time-review").toHaveCount(0);
    expect(".cs-example-review").toHaveCount(0);
});

test("people with the same name keep their own earlier values and exact names come first", async () => {
    const ui = await openReview([]);
    const row = draft(1, {pack: "late_groups", comparison_before_lines: [["Alex", "Worker"], ["Alex", "Manager"]],
        comparison_after_lines: [["Alex", "Manager"], ["Alex", "Worker"]],
        person_choices: [{name: "Alex Aaron"}, {name: "Alex"}]});
    expect(ui.comparison(row).map(item => [item.before, item.after])).toEqual([["Worker", "Manager"], ["Manager", "Worker"]]);
    expect(ui.matchesFor(row, {index: 0, name: "alex"})[0].name).toBe("Alex");
});

test("choosing again keeps each still active match selected", async () => {
    onRpc("pb.cs.plan", "change_review", () => review([draft(1, {pack: "week_people", blocked: "Check the names.",
        people_to_choose: [{index: 0, name: "Alex", selected: 31}, {index: 1, name: "Kim"}],
        person_choices: [{id: 31, name: "Alex"}]})]));
    await openReview([draft(1, {pack: "week_people", can_rematch: true})]);
    await check();
    await control("Choose the people again").click();
    expect(".cs-match select:first").toHaveValue("31");
    expect(".cs-match button:contains('Use these people')").not.toBeEnabled();
});

// Sample controller response. The server test checks it against the shared grammar.
const moneyRules = {"whole": ["([0-9]+|[1-9][0-9]{0,2}(?: [0-9]{3})+)", "([1-9][0-9]{0,2}(?:\\.[0-9]{3}){2,}|[1-9][0-9]{0,2}(?:,[0-9]{3}){2,})", "([1-9][0-9]{0,2}[.,][0-9]{3})"], "decimal": ["([1-9][0-9]?(?:,[0-9]{2})+,[0-9]{3})(?:\\.([0-9]+))?", "([0-9]+|[1-9][0-9]{0,2}(?: [0-9]{3})+)(?:[.,]([0-9]+))?", "([1-9][0-9]{0,2}(?:\\.[0-9]{3}){2,}|[1-9][0-9]{0,2}(?:,[0-9]{3}){2,})", "([1-9][0-9]{0,2}(?:\\.[0-9]{3})+),([0-9]+)", "([1-9][0-9]{0,2}(?:,[0-9]{3})+)\\.([0-9]+)"], "ambiguous": "[1-9][0-9]{0,2}[.,][0-9]{3}", "paddedGroup": "0[0-9]{1,2}[.,][0-9]{3}", "zeroGroup": "0[0-9]{0,2}[ .,][0-9]{3}(?:[ .,][0-9]+)*", "maxLength": 64, "maxDigits": 12};
const moneyReasons = {
    "trailingZeros": "Leave out extra zeros after the decimal point. For example, write 12.5 or 12500.",
    "empty": "Type an amount.",
    "invalid": "Use numbers only, like 500000.",
    "negative": "The amount cannot be below zero.",
    "noCents": "This currency has no cents. Type a whole amount, like 500000.",
    "decimals": "Use at most %(digits)s decimal places.",
    "oneDecimal": "Use at most 1 decimal place.",
    "large": "This amount is too large.",
    "positive": "Enter an amount above zero.",
    "ambiguous": "Type 1000 or 1000.00.",
    "ambiguousThree": "For three decimal places, type 12.3450. For thousands, type 12345."
};
const moneyMessages = {rules: moneyRules, ...moneyReasons};
// Input, then the value or refusal for zero, two and three decimal places.
// The browser only previews typed amounts. The server also checks stored file text.
const historyMoneyCases = [
    ["1234.500", "noCents", "trailingZeros", "trailingZeros"],
    ["12.500", "noCents", "trailingZeros", "trailingZeros"],
    ["1.250", "noCents", "trailingZeros", "trailingZeros"],
    ["1.500000", "noCents", "trailingZeros", "trailingZeros"],
    ["0.500", "noCents", "trailingZeros", "trailingZeros"],
    ["500.000", 500000, "trailingZeros", "trailingZeros"],
    ["500.125", "noCents", 500.125, 500.125],
    ["1.250001", 1.250001, 1.250001, 1.250001],
    ["1.0", 1, 1, 1],
    ["1.5e+2", 150, 150, 150]
];
const moneyCases = [
    ["12.500", 12500, "ambiguous", "ambiguousThree"],
    ["1.250", 1250, "ambiguous", "ambiguousThree"],
    ["1.500000", "noCents", "decimals", "decimals"],
    [0.30000000000000004, 0, 0.3, 0.3],
    [3.3000000000000003, 3, 3.3, 3.3],
    [1234.5600000000002, 1235, 1234.56, 1234.56],
    [19.999999999999996, 20, 20, 20],
    [1.005, 1, 1.01, 1.005],
    ["0.125", "noCents", "decimals", 0.125],
    ["0,125", "noCents", "decimals", 0.125],
    ["12.345", 12345, "ambiguous", "ambiguousThree"],
    ["12.3450", "noCents", "decimals", 12.345],
    ["12,3450", "noCents", "decimals", 12.345],
    ["1,23,456", 123456, 123456, 123456],
    ["12,34,56,789.25", "noCents", 123456789.25, 123456789.25],
    ["1,2,345", "invalid", "invalid", "invalid"],
    ["500000,00", 500000, 500000, 500000],
    ["500.000,00", 500000, 500000, 500000],
    ["500,000.00", 500000, 500000, 500000],
    ["500000.01", "noCents", 500000.01, 500000.01],
    ["500000", 500000, 500000, 500000],
    ["500 000", 500000, 500000, 500000],
    ["500\u00a0000", 500000, 500000, 500000],
    ["500\u202f000", 500000, 500000, 500000],
    [500000.0, 500000, 500000, 500000],
    ["                                                          500000", 500000, 500000, 500000],
    ["-1", "negative", "negative", "negative"],
    [-1, "negative", "negative", "negative"],
    [true, "invalid", "invalid", "invalid"],
    ["1e6", "invalid", "invalid", "invalid"],
    ["1 00", "invalid", "invalid", "invalid"],
    ["1.20.000", "invalid", "invalid", "invalid"],
    ["1234567890123", "large", "large", "large"],
    [1000000000000, 1000000000000, 1000000000000, 1000000000000],
    ["0.0001", "noCents", "decimals", "decimals"],
    ["\ufeff500", "invalid", "invalid", "invalid"],
    ["\u200b500", "invalid", "invalid", "invalid"],
    ["\u200c500", "invalid", "invalid", "invalid"],
    ["\u2060500", "invalid", "invalid", "invalid"],
    ["500\u200d", "invalid", "invalid", "invalid"],
    ["                                                           500000", "large", "large", "large"],
    ["0 500", "noCents", "invalid", "invalid"],
    ["01 000", "noCents", "invalid", "invalid"],
    ["000 000", "noCents", "invalid", "invalid"],
    ["01.000.000", "noCents", "invalid", "invalid"],
    ["00,500,000", "noCents", "invalid", "invalid"],
    ["000,000.00", "noCents", "invalid", "invalid"],
    ["1234567890123.00", "large", "large", "large"],
    ["", "empty", "empty", "empty"],
    ["1.000", 1000, "ambiguous", "ambiguousThree"],
    ["1,000", 1000, "ambiguous", "ambiguousThree"],
    ["500.000", 500000, "ambiguous", "ambiguousThree"],
    ["500,000", 500000, "ambiguous", "ambiguousThree"],
    ["0.500", "noCents", "decimals", 0.5],
    ["00.500", "noCents", "decimals", "ambiguousThree"],
    ["001,000", "noCents", "decimals", "ambiguousThree"],
    ["000,500", "noCents", "decimals", "ambiguousThree"],
    ["500.5", "noCents", 500.5, 500.5],
    ["500,5", "noCents", 500.5, 500.5],
    ["1.000,25", "noCents", 1000.25, 1000.25],
    ["1,000.25", "noCents", 1000.25, 1000.25],
    ["1000.00", 1000, 1000, 1000],
    [500.5, 501, 500.5, 500.5],
    ["123456789012.00", 123456789012, 123456789012, 123456789012],
    ["123456789012.34", "noCents", 123456789012.34, 123456789012.34],
    ["1,000.123", "noCents", "decimals", 1000.123],
    ["1.000,123", "noCents", "decimals", 1000.123],
    ["1000.000", "noCents", "decimals", 1000],
    ["1500,000", "noCents", "decimals", 1500],
    ["1500.000", "noCents", "decimals", 1500],
    ["1500.0000", "noCents", "decimals", 1500],
    ["1.000,000", "noCents", "decimals", 1000],
    ["1,000.000", "noCents", "decimals", 1000],
    ["1 000 000,000", "noCents", "decimals", 1000000],
    ["1500000.0", 1500000, 1500000, 1500000],
    ["1.500.000", 1500000, 1500000, 1500000],
    [1.234, 1, 1.23, 1.234],
    ["123456789012.123", "noCents", "decimals", 123456789012.123],
    [0, 0, 0, 0],
    ["0", 0, 0, 0],
    [500.0, 500, 500, 500],
    ["123456789012", 123456789012, 123456789012, 123456789012],
    ["1,000,000", 1000000, 1000000, 1000000],
    [null, "empty", "empty", "empty"],
    [" \t ", "empty", "empty", "empty"],
    ["abc", "invalid", "invalid", "invalid"],
    ["SGD 500", "invalid", "invalid", "invalid"],
    ["$5", "invalid", "invalid", "invalid"],
    ["-5", "negative", "negative", "negative"],
    ["\u22125", "negative", "negative", "negative"],
    ["1000.555", "noCents", "decimals", 1000.555],
    ["1,000.50", "noCents", 1000.5, 1000.5],
    ["500.1234", "noCents", "decimals", "decimals"]
];

test("money previews use the same cases as the server", () => {
    for (const [unit, digits, language] of [["VND", 0, "vi-VN"], ["IDR", 0, "id-ID"], ["SGD", 2, "en-SG"],
        ["USD", 2, "en-US"], ["KWD", 3, "en-US"], ["BHD", 3, "en-US"]]) {
        const parse = (raw, positive) => moneyPreview(raw, {unit, digits}, moneyMessages, language, positive);
        for (const [raw, ...expected] of moneyCases) {
            const result = parse(raw);
            const wanted = expected[[0, 2, 3].indexOf(digits)];
            if (typeof wanted === "number") expect(result.value).toBe(wanted);
            else expect(result.error).toBe(moneyReasons[wanted].replace("%(digits)s", digits));
        }
        expect(parse("0", true).error).toBe(moneyMessages.positive);
        expect(parse(Infinity).error).toBe(moneyMessages.invalid);
        expect(parse("500000").text).toBe(unit + (digits ? " 500,000" : " 500.000"));
    }
});

test("a saved approval limit keeps its fraction when new amounts require whole units", () => {
    const spec = {unit: "VND", digits: 0, currency: true};
    const preview = raw => moneyPreview(raw, spec, moneyMessages, "en-US");
    expect(preview(500.25).value).toBe(500.25);
    expect(preview(500.25).text).toBe("VND 500.25");
    expect(preview(" 500.25 ").error).toBe(moneyMessages.noCents);
    expect(preview(1e12).value).toBe(1e12);
    expect(preview(1e15).error).toBe(moneyMessages.large);
});

test("untouched budgets keep the currency precision and large numeric amounts", () => {
    const spec = {unit: "IDR", digits: 0, stored_digits: 2};
    for (const value of [1500000.5, 1000000000000]) {
        expect(moneyPreview(value, spec, moneyMessages, "id-ID").value).toBe(value);
    }
    expect(moneyPreview("1500000.5", spec, moneyMessages, "id-ID").error).toBe(moneyMessages.noCents);
});

test("a zero claim limit explains the effect for the chosen year", () => {
    const form = timeForm("claim_year_limits", {currency: "VND", digits: 0, year: 2027,
        zero: "Staff without their own limit cannot claim this in %(year)s.", kinds: {7: "Meals"},
        titles: ["Kind of expense", "Year", "Yearly limit"], limits: [], add: "Add"},
        [{kind: 7, year: 2027, currency: "VND", amount: 50}]);
    const hint = form.target.querySelector(".cs-money-preview");
    form.set("amount", "0");
    expect(hint.textContent).toBe("VND 0 · Staff without their own limit cannot claim this in 2027.");
    form.set("year", "2028");
    expect(hint.textContent).toBe("VND 0 · Staff without their own limit cannot claim this in 2028.");
    form.set("amount", "50");
    expect(hint.textContent).toBe("VND 50");
    form.set("amount", "");
    expect(hint.textContent).toBe("Type an amount.");
});

test("a stored three-decimal amount is distinct from ambiguous typed text", () => {
    const form = timeForm("claim_year_limits", {currency: "KWD", digits: 3, year: 2028,
        kinds: {7: "Meals"}, titles: ["Kind of expense", "Year", "Yearly limit"], limits: [], add: "Add"},
        [{kind: 7, year: 2028, currency: "KWD", amount: 1.234}]);
    const hint = form.target.querySelector(".cs-money-preview");
    expect(form.read()[0].amount).toBe(1.234);
    expect(hint.textContent).toBe("KWD " + new Intl.NumberFormat(
        document.documentElement.lang.replace("_", "-") || undefined).format(1.234));
    form.set("amount", "1.234");
    expect(hint.textContent).toBe(moneyMessages.ambiguousThree);
});

test("claim and budget amounts preview as typed and send the original string", () => {
    for (const control of ["schedule_budget", "claim_year_limits"]) {
        for (const currency of ["VND", "IDR", "SGD", "USD"]) {
            const digits = ["VND", "IDR"].includes(currency) ? 0 : 2;
            const form = timeForm(control, {currency, digits, decimals: digits, year: 2028, departments: {},
                kinds: {7: "Meals"}, titles: ["Kind of expense", "Year", "Yearly limit"], limits: [], add: "Add"},
                [control === "schedule_budget" ? {week_start: "2028-01-03", amount: 500} :
                    {kind: 7, year: 2028, currency, amount: 500}]);
            const hint = form.target.querySelector(".cs-money-preview");
            expect(hint.textContent).toBe(currency + " 500");
            form.set("amount", "500.000");
            expect(form.read()[0].amount).toBe("500.000");
            const format = new Intl.NumberFormat(document.documentElement.lang.replace("_", "-") || undefined);
            expect(hint.textContent).toBe(digits ? moneyMessages.ambiguous : currency + " " + format.format(500000));
            form.set("amount", "1,000.25");
            expect(hint.textContent).toBe(digits ? currency + " " + format.format(1000.25) : moneyMessages.noCents);
        }
    }
});

function timeForm(control, choices, initial, extra = {}) {
    const target = document.createElement("div");
    getFixture().append(target);
    const labels = {money: moneyMessages, pick: "Choose", remove: "Remove", remove_row: "Remove row %s", add: "Add",
        dayOff: "Day off", dayNumber: "Day %s", weekNumber: "Week %s", dayForTime: "Day for %s",
        savedPattern: "Edit a saved pattern", currentSettings: "Current settings", missingChoice: "Choose again",
        removeMissing: "Untick this box", rulesUnavailable: "Rules unavailable", ...extra};
    const read = timeControl(target, {control, choices}, initial, labels, () => {});
    const box = key => target.querySelector(`[data-box="${key}"]`);
    const set = (key, value) => {
        const field = box(key);
        field.value = value;
        field.dispatchEvent(new Event("input", {bubbles: true}));
    };
    return {target, read, box, set};
}

test("shift table excludes shared shifts and preserves two separate breaks", () => {
    const choices = {rows: [{shift_id: 3, name: "Morning", start: "08:00", end: "16:00", minutes: 30},
        {shift_id: 4, name: "Shared", fixed: "Shared with another company."}],
    columns: {overtime_from: "Finish", break_start: "First", break_minutes: "Minutes",
        second_break_start: "Second", second_break_minutes: "Minutes"}};
    const {target, read, set} = timeForm("table", choices, []);
    expect(target.querySelector("[data-box=break_start]").getAttribute("aria-label")).toBe("Morning · First");
    set("break_start", "11:00");
    set("break_minutes", "20");
    set("second_break_start", "14:00");
    set("second_break_minutes", "10");
    expect(read()).toEqual([{shift_id: 3, overtime_from: "16:00", break_start: "11:00", break_minutes: 20,
        second_break_start: "14:00", second_break_minutes: 10}]);
    expect(target.querySelectorAll(".cs-leave-row").length).toBe(2);
    target.querySelector(".cs-leave-table").resizeObserver.disconnect();
});

test("each staff audience submits just its own list, without employee IDs", () => {
    const choices = {audience: {everyone: "Everyone", departments: "Departments", names: "Named people"},
        departments: {23: "Packing"}, groups: {worker: "Worker", manager: "Manager"}};
    const {target, read, set} = timeForm("late_groups", choices, [{group: "worker", audience: "names",
        people: ["Alex"], employee_ids: [19]}]);
    const names = target.querySelector("textarea");
    names.value = "Alex\n  Sam  \n";
    names.dispatchEvent(new Event("input"));
    expect(read()).toEqual([{group: "worker", audience: "names", people: ["Alex", "Sam"], departments: []}]);
    set("audience", "departments");
    const department = target.querySelector("input[type=checkbox]");
    department.checked = true;
    department.dispatchEvent(new Event("input"));
    expect(read()).toEqual([{group: "worker", audience: "departments", people: [], departments: [23]}]);
    set("audience", "everyone");
    expect(read()).toEqual([{group: "worker", audience: "everyone", people: [], departments: []}]);
});

test("saved rotations keep every team in order and show one-based start days", () => {
    const pattern = {name: "Early", days: [11, false, 11, false], start_date: "2027-01-04",
        teams: [{name: "A", offset: 0}, {name: "B", offset: 2}], department_id: false, work_on_holidays: false};
    const {set, read, target} = timeForm("repeating_roster", {rows: [pattern], maximum: 56,
        maximum_teams: 8, shifts: {11: "Morning"}, departments: {}}, []);
    set("selection", "Early");
    expect([...target.querySelectorAll('[data-box="day"]')].map(el => el.value)).toEqual(["1", "3"]);
    set("day", "2");
    expect(read()[0].teams).toEqual([{name: "A", offset: 1}, {name: "B", offset: 2}]);
    expect(pattern.teams[0].offset).toBe(0);
});

test("a day off permits 31 inclusive days across month boundaries", () => {
    const {box, set} = timeForm("days_off", {kinds: {company: "Day off"}}, []);
    set("date", "2028-02-01");
    expect(box("date_to").min).toBe("2028-02-01");
    expect(box("date_to").max).toBe("2028-03-02");
});

test("archived shifts stay visibly unresolved and shift names are alphabetical", () => {
    const week = {name: "Office", weeks: [[99, 4, false, false, false, false, false]]};
    const {box, read, set} = timeForm("work_weeks", {rows: [week], maximum: 8,
        shifts: {4: "Zulu", 30: "Early"}}, []);
    expect(box("selection").closest("label").firstChild.textContent).toBe("Edit a saved pattern");
    set("selection", "Office");
    expect(box("0").selectedOptions[0].textContent).toBe("Choose again");
    expect(box("0").getAttribute("aria-invalid")).toBe("true");
    expect(box("0").options[1].textContent).toBe("Early");
    expect(read()[0].weeks[0][0]).toBe(99);
    set("0", "");
    expect(read()[0].weeks[0][0]).toBe(false);
    expect(box("0").hasAttribute("aria-invalid")).toBe(false);
});

test("cover retains a pending Date choice and flags an unavailable department", () => {
    const choices = {departments: {4: "Zulu", 30: "Accounts"}, shifts: {}, weekdays: {0: "Monday"}};
    const {target, box, read, set} = timeForm("shift_cover", choices,
        [{department_id: 99, weekday: "0", required_headcount: 1}]);
    expect(box("department_id").selectedOptions[0].textContent).toBe("Choose again");
    expect(box("department_id").options[1].textContent).toBe("Accounts");
    set("department_id", "30");
    set("when", "date");
    target.querySelector(".cs-time-table > button").click();
    expect(read().length).toBe(2);
    expect(box("when").value).toBe("date");
    expect(box("date").closest("label").hidden).toBe(false);
    expect(read()[0].department_id).toBe(30);
    expect(read()[0].weekday).toBe(false);
});

test("people pickers sort weeks and departments by name and retain removed departments", () => {
    const choices = {audience: {departments: "Departments"}, departments: {4: "Zulu", 30: "Accounts"},
        weeks: {4: {name: "Night", count: 1}, 30: {name: "Early", count: 1}}, modes: {replace: "Move"}};
    const {target, box, read} = timeForm("week_people", choices,
        [{audience: "departments", departments: [99], week_id: 4, start_week: 1, mode: "replace"}]);
    expect(box("week_id").options[1].textContent).toBe("Early");
    const labels = [...target.querySelectorAll("fieldset label")].map(label => label.textContent);
    expect(labels).toEqual(["Accounts", "Zulu", "Untick this box"]);
    expect(read()[0].departments).toEqual([99]);
    const removed = target.querySelector("fieldset label:last-child input");
    removed.checked = false;
    removed.dispatchEvent(new Event("input", {bubbles: true}));
    expect(read()[0].departments).toEqual([]);
});

test("unavailable overtime does not throw or manufacture an answer", () => {
    const {target, read} = timeForm("overtime_rules", {}, {});
    expect(target.textContent).toBe("Rules unavailable");
    expect(read()).toBe(undefined);
});

test("existing schedule amounts are readable without becoming new answers", () => {
    const choices = {departments: {}, decimals: 2, current_lines: [["Office", "USD 100"]]};
    const {target, read} = timeForm("schedule_budget", choices, []);
    expect(target.querySelector("details p").textContent).toBe("Office · USD 100");
    expect(read()).toEqual([{}]);
});

test("named rows reopen, including Monday, zero headcount and an exact budget", () => {
    const shifts = {11: "Morning"};
    for (const [control, choices, row] of [
        ["work_weeks", {shifts, maximum: 8}, {name: "Week", weeks: [[11, 11, 11, 11, 11, false, false]]}],
        ["days_off", {kinds: {company: "Company day off"}}, {name: "Day", date: "2027-01-02", kind: "company"}],
        ["schedule_budget", {departments: {}, currency: "USD", decimals: 2}, {week_start: "2027-01-04", amount: 240.25}],
        ["shift_cover", {shifts, departments: {}, weekdays: {0: "Monday"}}, {weekday: "0", required_headcount: 0}],
    ]) {
        const {read, box} = timeForm(control, choices, [row]);
        expect(read()).toEqual([row]);
        if (control === "shift_cover") {
            expect(box("weekday").value).toBe("0");
            expect(box("required_headcount").value).toBe("0");
        }
    }
});

test("overtime keeps one date, clock times and breaks, and limits finishing times to shift groups", () => {
    const choices = {
        suggested_date: "2027-01-01", date_limits: ["2026-01-01", "2027-12-31"],
        sections: ["groups", "bands", "overtime_breaks", "other"].map(key => ({key, label: key})),
        labels: {name: "Group", date_from: "Start date", method: "How to count", shift_id: "Shift"},
        times: {from: "From", to: "Before", count: "Count up to"}, next_day: "Next day",
        shifts: [{id: 9, name: "Evening", normal_end: 1380, has_rules: true}],
        options: {basis: {shift: "After shift", weekly: "Weekly"}, method: {bands: "Finishing times", exact: "Minutes", blocks: "Full blocks"},
            minimum_mode: {all: "All"}, shift_choice: {roster: "Rota", auto: "Closest"}, absence: {review: "Check"}},
        limits: {minimum: [0, 1440], threshold: [0, 168], block: [1, 1440], required_normal: [0, 24],
            grace: [0, 60], minutes: [1, 360], match_minutes: [1, 360], tie_minutes: [1, 120]},
        allowance_later: "Set up an allowance first.", maximum_groups: 30, maximum_breaks: 8,
    };
    const initial = {groups: [{key: "evening", name: "Evening", basis: "shift", method: "bands",
        bands: [{shift_id: 9, from: "23:30", to: "01:00", to_day: 1, count: "00:00", count_day: 1}]}],
    overtime_breaks: [{start: "23:30", minutes: 10}], shift_choice: "roster", absence: "review"};
    const {target, box, set, read} = timeForm("overtime_rules", choices, initial, {
        sameDay: "Same day", laterDays: "%s days later", autoDay: "Use shift times", finish: "Finish",
    });
    expect(target.querySelectorAll("[data-box=date_from]").length).toBe(1);
    expect(target.querySelector('[data-time-group="0"] [data-box=name]')).toBe(box("name"));
    expect(target.querySelector('[data-time-pause="0"] [data-box=start]')).toBe(box("start"));
    expect(box("date_from").value).toBe(choices.suggested_date);
    expect(box("to_day").value).toBe("1");
    expect(box("to_day").getAttribute("aria-label")).toBe("Day for Before");
    expect(box("absence").closest("details").open).toBe(false);
    set("count", "00:30");
    set("minutes", "15");
    expect(read().groups[0].bands[0].count).toBe("00:30");
    expect(read().overtime_breaks).toEqual([{start: "23:30", minutes: 15}]);
    set("basis", "weekly");
    expect(box("method").querySelector('[value="bands"]').disabled).toBe(true);
    expect(read().groups[0].method).toBe("exact");
    expect(read().groups[0].bands).toEqual([]);
    expect(initial.groups[0].bands[0].count).toBe("00:00");
    set("threshold", "");
    expect(read().groups[0].threshold).toBe("");
    set("basis", "shift");
    set("method", "blocks");
    set("block", "");
    set("grace", "");
    expect(read().groups[0].block).toBe("");
    set("method", "exact");
    set("shift_choice", "auto");
    set("match_minutes", "");
    set("tie_minutes", "");
    expect(read().match_minutes).toBe("");
    set("shift_choice", "roster");
    const page = read();
    for (const key of ["block", "threshold", "grace"]) expect(Object.hasOwn(page.groups[0], key)).toBe(false);
    for (const key of ["match_minutes", "tie_minutes"]) expect(Object.hasOwn(page, key)).toBe(false);
    target.querySelector(".cs-leave-table").resizeObserver.disconnect();
});

test("week rows show shift times and keep the shift selection", () => {
    const {box, read} = timeForm("work_weeks", {maximum: 8, shifts: {4: "Early"},
        shift_times: {4: "08:00–16:00"}}, [{name: "Week", weeks: [[4, false, false, false, false, false, false]]}]);
    expect(box("0").selectedOptions[0].textContent).toBe("Early · 08:00–16:00");
    expect(box("0").closest("[data-time-row]").dataset.timeRow).toBe("0");
    expect(read()[0].weeks[0][0]).toBe(4);
});

test("the budget shows grouped currency and keeps typed digits", () => {
    const {target, read, set} = timeForm("schedule_budget", {currency: "VND", decimals: 0, departments: {}},
        [{week_start: "2027-01-04", amount: 25000000}], {budget: "Budget"});
    const format = new Intl.NumberFormat(document.documentElement.lang.replace("_", "-") || undefined);
    expect(target.querySelector(".cs-time-amount").textContent).toBe("VND " + format.format(25000000));
    set("amount", "1234567");
    expect(target.querySelector(".cs-time-amount").textContent).toBe("VND " + format.format(1234567));
    expect(Number(read()[0].amount)).toBe(1234567);
});

const payLabels = {payScheme: "Pay scheme", taxMonth: "First month", dayBasis: "Working days",
    fixedDays: "Days per month", month: "Month", closeDate: "Closing date", payday: "Payday",
    reminders: "Days before closing", reminderHelp: "Use commas", closed: "Closed"};
const paySchemes = [
    {id: 17, name: "Workshop", country: "Vietnam", currency: "VND", status: "Live"},
    {id: 42, name: "Office", country: "India", currency: "INR", status: "Draft"},
];

test("tax months follow the scheme, not the submitted row order", () => {
    const form = timeForm("tax_year_start", {schemes: paySchemes, options: {1: "January", 4: "April"}},
        [{scheme_id: 42, month: "4"}, {scheme_id: 17, month: "1"}], payLabels);
    expect(form.target.textContent.includes("Vietnam · VND · Live")).toBe(true);
    expect(form.target.textContent.includes("India · INR · Draft")).toBe(true);
    expect(form.box("month").value).toBe("1");
    form.set("month", "4");
    expect(form.read()).toEqual([{scheme_id: 17, month: "4"}, {scheme_id: 42, month: "4"}]);
    expect(form.target.querySelectorAll("button").length).toBe(0);
});

test("only fixed days send a number, and switching back restores the typed amount", () => {
    const form = timeForm("normal_days", {schemes: paySchemes.slice(0, 1), options: {calendar: "Calendar", fixed: "Fixed"}},
        [{scheme_id: 17, standard_day_basis: "calendar"}], payLabels);
    const amount = form.box("fixed_standard_days");
    expect(amount.closest("label").hidden).toBe(true);
    form.set("standard_day_basis", "fixed");
    expect(amount.closest("label").hidden).toBe(false);
    form.set("fixed_standard_days", "21.5");
    expect(form.read()[0].fixed_standard_days).toBe(21.5);
    form.set("standard_day_basis", "calendar");
    expect(form.read()).toEqual([{scheme_id: 17, standard_day_basis: "calendar"}]);
    form.set("standard_day_basis", "fixed");
    expect(amount.value).toBe("21.5");
});

test("pay dates preserve closed history, edit the right row and keep suggestions unchanged", () => {
    const suggested = [
        {month: "2027-03-01", cutoff_date: "2027-03-20", pay_date: "2027-03-15", reminder_offset_days: "2,0"},
        {month: "2027-04-01", cutoff_date: "2027-04-20", pay_date: "2027-05-14", reminder_offset_days: "5,2,0"},
    ];
    const form = timeForm("pay_month_dates", {scheme: "Office · INR", suggested, closed: {"2027-03-01": suggested[0]}}, null, payLabels);
    expect(form.target.textContent.includes("Office · INR")).toBe(true);
    const first = form.target.querySelector('[data-time-row="0"]');
    expect(first.textContent.includes("Closed")).toBe(true);
    expect(first.querySelector("input")).toBe(null);
    expect(first.textContent.includes("2027-03-15")).toBe(false);
    const stale = timeForm("pay_month_dates", {scheme: "Office", closed: {"2027-03-01": suggested[0]}},
        [{...suggested[0], pay_date: "2027-03-25"}], payLabels);
    expect(stale.read()).toEqual([suggested[0]]);
    expect(form.box("pay_date").closest("[data-time-row]").dataset.timeRow).toBe("1");
    form.set("pay_date", "2027-05-17");
    form.set("reminder_offset_days", "3,0");
    expect(form.read()).toEqual([suggested[0], {...suggested[1], pay_date: "2027-05-17", reminder_offset_days: "3,0"}]);
    expect(suggested[1].pay_date).toBe("2027-05-14");
});

test("tax years compare each scheme and open the separate statutory screen only when installed", async () => {
    const row = draft(1, {pack: "tax_year_start", before_lines: [["Office · INR", "January"]],
        after_lines: [["Office · INR", "April"]], confirmations: [{code: "scheme_42", message: "This scheme is in use."}],
        implementer_link: {label: "Tax tables and funds", action: "pb_statutory.action_pb_statutory", context: {}}});
    const ui = await openReview([row]);
    await check();
    expect(".cs-time-review").toHaveText(/Office · INR.*January.*April/s);
    expect(".cs-draft-check button:contains('Confirm and save')").not.toBeEnabled();
    let opened;
    ui.action = {doAction: async action => { opened = action; }};
    await control("Tax tables and funds").click();
    expect(opened).toBe("pb_statutory.action_pb_statutory");
    ui.state.data.rows[0].implementer_link.action = false;
    await animationFrame();
    expect(".cs-draft-check button:contains('Tax tables and funds')").toHaveCount(0);
});

const peopleLabels = {
    jobTitle: "Job title", level: "Level", sharedLevel: "Shared level. Its name stays the same.",
    code: "Code", name: "Name", team: "Team", scopeName: "Full name or work email",
    figures: "Which figures?", limitTo: "Limit to", keepLimit: "This cannot remove an existing limit.",
};

test("Branding is a note with a single link and no save, tick or undo", async () => {
    const detail = "Set the name and colour on the Branding screen. It changes the opening screen for every company on this site.";
    const link = {label: "Open in settings", action: "pb_settings.action_pb_settings_hub", context: {pb_lens: "branding"}};
    const ui = await openReview([draft(1, {kind: "manual", pack: "site_brand", text: "Example portal · #123abc",
        detail, blocked: detail, link, read_only: true, can_undo: false})]);
    expect(ui.selectable).toEqual([]);
    expect(".cs-draft-item, .cs-review input[type=checkbox]").toHaveCount(0);
    expect(".cs-table button:contains('Confirm')").toHaveCount(0);
    expect(".cs-table button:contains('Undo')").toHaveCount(0);
    expect(".cs-table button:contains('Open in settings')").toHaveCount(1);
    expect(document.querySelector(".cs-table").textContent.split(detail).length).toBe(2);
    let target;
    ui.action = {doAction: async (action, options) => { target = [action, options.additionalContext]; }};
    await contains(".cs-table button:contains('Open in settings')").click();
    expect(target).toEqual([link.action, link.context]);
});

test("Branding shows an instruction instead of an inaccessible link", async () => {
    const detail = "Ask a Settings administrator to open Branding for you.";
    await openReview([draft(1, {kind: "manual", pack: "site_brand", detail, blocked: detail, read_only: true,
        link: {label: "Open in settings", action: false}})]);
    expect(".cs-table button:contains('Open in settings')").toHaveCount(0);
    expect(document.querySelector(".cs-table").textContent.includes(detail)).toBe(true);
});

test("first-day settings open the Joining tab in People", async () => {
    const link = {label: "People › Joining › Papers to sign",
        action: "pb_people_hub.action_pb_people_hub", context: {pb_lens: "joining"}};
    const ui = await openReview([draft(1, {pack: "joiner_note", link})]);
    let target;
    ui.action = {doAction: async (action, options) => { target = [action, options.additionalContext]; }};
    await check();
    await control("Open in settings").click();
    expect(target).toEqual([link.action, link.context]);
});

test("a job blocked before confirmation has no group tick or save button", async () => {
    const row = draft(1, {pack: "job_levels", read_only: true, blocked: "Ask someone in Hiring to add this job."});
    const ui = await openReview([row]);
    expect(document.querySelector(".cs-draft-row").textContent.split(row.blocked).length).toBe(2);
    await check();
    expect(ui.selectable).toEqual([]);
    expect(".cs-draft-item input").toHaveCount(0);
    expect(".cs-draft-check button:contains('Confirm')").toHaveCount(0);
});

test("company refusals keep a labelled Before column and have no tick box", async () => {
    const row = draft(1, {pack: "joiner_note", name: "First-day note", read_only: true,
        before_lines: [], summary: "Front desk", short_summary: "Front desk", blocked: "Ask someone in HR."});
    const ui = await openReview([row]);
    await check();
    expect(ui.selectable).toEqual([]);
    expect(".cs-draft-item input").toHaveCount(0);
    expect(".cs-time-review .cs-leave-name strong").toHaveText("First-day note");
    expect(".cs-time-review .cs-leave-header").toHaveText(/Before/);
    expect(".cs-time-review .cs-time-after .cs-sentence").toHaveText("Front desk");
    expect(".cs-draft-check button:contains('Confirm')").toHaveCount(0);
});

test("long lists show a count, then one full comparison, with a reason for a skipped save", async () => {
    const lines = [["Assembly", "A · Labour"], ["Shipping", "B · Freight"]];
    const row = draft(1, {pack: "cost_centres", short_summary: "2 rows", after_lines: lines,
        before_lines: [["Assembly", "None"], ["Shipping", "None"]], confirmations: [{code: "links", message: "2 contracts"}]});
    const ui = await openReview([row]);
    expect(".cs-draft-row p").toHaveText("2 rows");
    await check();
    expect(".cs-time-review .cs-leave-row").toHaveCount(2);
    expect(document.querySelector(".cs-draft-check").textContent.split("B · Freight").length).toBe(2);
    expect(ui.readBackLines({...row, read_back: lines, current_lines: lines})).toEqual([]);
    ui.state.data.batch_summary = {saved: 0, not_saved: 1};
    ui.state.data.rows[0].batch_reason = "2 contracts";
    ui.state.data.batch_skipped = [{name: row.name, reason: "2 contracts"}];
    expect(ui.batchLabel).toBe("0 saved, 1 not saved · 1 needs your tick first.");
});

test("an unsafe country stays read-only with the company settings link", async () => {
    const reason = "Ask your Payobook team to set the country.";
    const link = {action: "pb_settings.action_pb_company_profile", label: "Open in settings", context: {}};
    const ui = await openReview([draft(1, {pack: "company_details", read_only: true, blocked: reason, link,
        before_lines: [["Country", "Not set yet"]], after_lines: [["Country", "Australia"]]})]);
    await check();
    expect(ui.selectable).toEqual([]);
    expect(".cs-draft-check").toHaveText(/Ask your Payobook team to set the country/);
    expect(".cs-draft-check button:contains('Confirm')").toHaveCount(0);
    expect(".cs-draft-check button:contains('Open in settings')").toHaveCount(1);
});

test("a blocked access draft can go back for correction without a save or group tick", async () => {
    let action;
    onRpc("pb.cs.plan", "change_review", ({ args }) => {
        action = args.slice(1);
        return review([]);
    });
    const ui = await openReview([draft(1, {pack: "people_scope", read_only: true, can_send_back: true,
        blocked: "Keep their current limit."})]);
    await check();
    expect(ui.selectable).toEqual([]);
    expect(".cs-draft-item input").toHaveCount(0);
    expect(".cs-draft-check button:contains('Confirm')").toHaveCount(0);
    await contains(".cs-return-reason textarea").edit("Check the limit.");
    await control("Send back to the client").click();
    expect(action).toEqual(["send_back", 1, {reason: "Check the limit."}]);
});

test("long work emails wrap in the main answer card on a narrow phone", () => {
    const page = document.createElement("div");
    page.className = "pbim pbgs cs-answers";
    page.style.width = "390px";
    page.innerHTML = '<div class="cs-pack" style="width:328px"><dl class="cs-pack-lines"><div><dt>Work email</dt><dd></dd></div></dl></div>';
    getFixture().append(page);
    const value = page.querySelector("dd");
    value.textContent = "a".repeat(60) + "@example.invalid";
    expect(getComputedStyle(value).overflowWrap).toBe("anywhere");
    expect(value.clientWidth > 0 && value.scrollWidth <= value.clientWidth).toBe(true);
    expect(page.querySelector(".cs-pack").scrollWidth <= 328).toBe(true);
});

test("a missing logo has a note and no single-choice picker", () => {
    const target = document.createElement("div");
    const view = {steps: [{id: "logo_use", control: "one", choices: {none: "No logo"}}],
        company_form: {no_logo: "There is no logo yet."}, initial: {}, value: {}};
    const controls = companyControl(target, view, {}, () => {});
    expect(target.textContent).toBe(view.company_form.no_logo);
    expect(target.querySelector("select")).toBe(null);
    expect(target.querySelector("a")).toBe(null);
    expect(controls[0][1]()).toBe("none");
    const admin = document.createElement("div");
    view.company_form.logo_settings = {href: "/bizapp/action-123", label: "Open in settings"};
    companyControl(admin, view, {}, () => {});
    expect(admin.querySelector("a").getAttribute("href")).toBe("/bizapp/action-123");
    expect(admin.querySelector("a").textContent).toBe("Open in settings");
});

test("group access undo needs the tick naming the person and company", async () => {
    const message = "Undo will restore the figures Sam could see for Example office.";
    await openReview([draft(1, {kind: "updated", pack: "people_scope", can_undo: true,
        confirmations: [{code: "restore-scope-9", message}]})]);
    await contains("button:contains('View saved answer')").click();
    const undo = ".cs-draft-check button:contains('Undo this change')";
    expect(".cs-ack").toHaveText(message);
    expect(undo).not.toBeEnabled();
    await contains(".cs-ack input").click();
    expect(undo).toHaveAttribute("aria-disabled", "false");
});

test("optional details keep blanks, remove explicitly and reopen without showing the instruction as text", () => {
    const target = document.createElement("div");
    getFixture().append(target);
    const labels = {pick: "Choose", keepValue: "Keep as it is", remove: "Remove", keepHelp: "Leave optional boxes blank."};
    const view = {
        steps: [
            {id: "email", question: "Email", control: "text", choices: {}},
            {id: "country_id", question: "Country", control: "one", choices: {1: "First"}},
            {id: "state_id", question: "Province", control: "one", choices: {}},
        ],
        value: {email: {remove: true}, country_id: 1, state_id: {remove: true}}, initial: {},
        company_form: {removable: ["email", "state_id"], regions: {}},
    };
    const controls = companyControl(target, view, labels, () => {});
    const values = () => Object.fromEntries(controls.map(([step, read]) => [step.id, read()]));
    const email = target.querySelector('[data-box="email"]');
    const remove = target.querySelector('input[type="checkbox"]');
    expect(values()).toEqual(view.value);
    expect(email.value).toBe("");
    expect(email.disabled).toBe(true);
    expect(remove.getAttribute("aria-label")).toBe("Email · Remove");
    remove.click();
    expect(email.disabled).toBe(false);
    expect(values().email).toBe("");
    email.value = "desk@example.invalid";
    remove.click();
    expect(values().email).toEqual({remove: true});
    remove.click();
    expect(values().email).toBe("desk@example.invalid");
    const province = target.querySelector('[data-box="state_id"]');
    expect(province.disabled).toBe(false);
    province.value = "";
    expect(values().state_id).toBe(false);
});

test("changing country leaves the street in place and clears the old province", () => {
    const target = document.createElement("div");
    getFixture().append(target);
    const view = {
        steps: [
            {id: "street", question: "Street", control: "text", choices: {max: 256}},
            {id: "country_id", question: "Country", control: "one", choices: {1: "First", 2: "Second", 3: "Third"}},
            {id: "state_id", question: "Province", control: "one", choices: {5: "North"}},
        ],
        value: {street: "Example lane", country_id: 1, state_id: 5}, initial: {},
        company_form: {regions: {1: {5: "North"}, 2: {6: "West"}}},
    };
    const controls = companyControl(target, view, {pick: "Choose", noProvince: "None"}, () => {});
    const values = () => Object.fromEntries(controls.map(([step, read]) => [step.id, read()]));
    expect(values()).toEqual(view.value);
    const [country, province] = target.querySelectorAll("select");
    const street = target.querySelector("input");
    street.value = "New lane";
    country.value = "2";
    country.dispatchEvent(new Event("input", {bubbles: true}));
    expect(target.querySelector("input") === street).toBe(true);
    expect(values()).toEqual({street: "New lane", country_id: 2, state_id: false});
    expect([...province.options].map(option => option.textContent)).toEqual(["None", "West"]);
    province.value = "6";
    expect(values().state_id).toBe(6);
    country.value = "3";
    country.dispatchEvent(new Event("input", {bubbles: true}));
    expect(province.closest("label").hidden).toBe(true);
    expect(values().state_id).toBe(false);
});

test("first-day boxes explain how pasted lines are saved and keep the full text for validation", () => {
    const target = document.createElement("div");
    getFixture().append(target);
    const view = {steps: ["place", "bring"].map(id => ({id, question: id, choices: {max: 500}, control: "text"})),
        value: {place: "Front desk\nLevel 2", bring: "Photo ID"}, initial: {},
        company_form: {removable: ["place", "bring"], line_help: "Each box in Joining holds one line."}};
    const labels = {keepValue: "Keep as it is", remove: "Remove", keepHelp: "Leave optional boxes blank."};
    const controls = companyControl(target, view, labels, () => {});
    expect(target.textContent.includes(view.company_form.line_help)).toBe(true);
    expect(target.querySelectorAll("textarea").length).toBe(2);
    expect(controls[0][1]()).toBe(view.value.place);
    target.querySelector("textarea").value = "a".repeat(501);
    expect(controls[0][1]().length).toBe(501);
    const bring = target.querySelector('[data-box="bring"]');
    const clear = target.querySelectorAll('input[type="checkbox"]')[1];
    clear.click();
    expect(bring.disabled).toBe(true);
    expect(controls[1][1]()).toEqual({remove: true});
    clear.click();
    expect(controls[1][1]()).toBe("Photo ID");
    bring.value = "";
    expect(controls[1][1]()).toBe("");
});

test("shared levels are marked and job rows can be added and removed", () => {
    const form = timeForm("job_levels", {jobs: ["Picker"], levels: [{name: "Starter", fixed: true}]},
        [{job: "Picker", level: "Starter"}], peopleLabels);
    expect(form.target.querySelector(".cs-time-amount").hidden).toBe(false);
    form.set("level", "Senior");
    expect(form.target.querySelector(".cs-time-amount").hidden).toBe(true);
    form.target.querySelector(".cs-time-table > button").click();
    expect(form.read().length).toBe(2);
    form.target.querySelector('[data-time-row="1"] .cs-time-remove').click();
    expect(form.read()).toEqual([{job: "Picker", level: "Senior"}]);
});

test("an existing cost centre fills its name and sends a numeric team", () => {
    const form = timeForm("cost_centres", {teams: {4: "Dispatch"}, centres: {OPS: "Operations"}}, [], peopleLabels);
    form.set("code", "OPS");
    expect(form.box("name").value).toBe("Operations");
    form.set("team", "4");
    expect(form.read()).toEqual([{code: "OPS", name: "Operations", team: 4}]);
    form.set("name", "Another name");
    form.set("code", "NEW");
    expect(form.read()[0].name).toBe("Another name");
});

test("access limits show names, retain a match and drop the previous choice when the limit changes", () => {
    const form = timeForm("people_scope", {names: {9: "Example person"}, company: {3: "Workshop"}, division: {},
        kinds: {company: "One company", all: "Everything", division: "One division"}},
        [{person: 9, kind: "company", ref: 3}], peopleLabels);
    expect(form.box("person").value).toBe("Example person");
    expect(form.target.textContent.includes("Full name or work email")).toBe(true);
    expect(form.box("kind").querySelector('[value="division"]')).toBe(null);
    form.set("kind", "all");
    expect(form.box("ref")).toBe(null);
    expect(form.read()).toEqual([{person: 9, kind: "all", ref: false}]);
    form.set("kind", "company");
    expect(form.read()[0].ref).toBe(false);
    form.set("person", "New name");
    form.set("ref", "3");
    expect(form.read()).toEqual([{person: "New name", kind: "company", ref: 3}]);
});

test("claim limits keep the year and currency and show fixed rows without names", () => {
    const form = timeForm("claim_year_limits", {year: 2028, currency: "SGD", digits: 2,
        kinds: {7: "Meals", 9: "Books"}, titles: ["Kind of expense", "Year", "Yearly limit"],
        current: "Current limits", fixed: "Another currency", everyone: "Everyone",
        add: "Add a limit", limits: [
            {year: 2028, kind: 7, label: "1 person has their own limit.", money: "SGD 1,200", fixed: true, personal: true},
            {year: 2028, kind: 9, money: "USD 100", fixed: true, personal: false}]}, []);
    expect(form.target.textContent.includes("1 person has their own limit.")).toBe(true);
    expect(form.target.textContent.includes("SGD 1,200")).toBe(false);
    expect(form.target.textContent.includes("USD 100")).toBe(true);
    expect(form.box("kind").querySelector('[value="9"]').disabled).toBe(true);
    form.set("kind", "7");
    form.set("amount", "0");
    expect(form.read()).toEqual([{year: 2028, currency: "SGD", kind: 7, name: "Meals", amount: "0"}]);
    form.set("year", "2029");
    expect(form.box("kind").querySelector('[value="9"]').disabled).toBe(false);
    form.target.querySelector(".cs-people-add").click();
    expect(form.read()[1]).toEqual({year: 2029, currency: "SGD"});
});

test("trip costs show the current names and submit additions only", () => {
    const choices = {items: ["Taxi"], title: "Trip cost", current: "Current trip costs",
        add: "Add a trip cost", help: "Ask your administrator to rename a cost or switch one off.",
        empty: "No trip costs yet."};
    const form = timeForm("trip_cost_types", choices, []);
    expect(form.target.querySelector("li").textContent).toBe("Taxi");
    expect(form.target.querySelector("input,select,a")).toBe(null);
    expect(form.target.querySelector(".pbgs-hint").textContent).toBe(choices.help);
    expect(form.read()).toEqual([]);
    form.target.querySelector(".cs-people-add").click();
    expect(form.target.querySelectorAll("input,select").length).toBe(1);
    form.set("name", "Train");
    expect(form.read()).toEqual([{name: "Train"}]);
    form.target.querySelector(".cs-time-remove").click();
    expect(form.read()).toEqual([]);
    const translated = timeForm("trip_cost_types", {...choices, names: {Taxi: "Xe taxi"}}, [{name: "Taxi"}]);
    expect(translated.box("name").value).toBe("Xe taxi");
    expect(translated.read()).toEqual([{name: "Xe taxi"}]);
    const path = "Expenses › Settings › Trip expense categories";
    const admin = timeForm("trip_cost_types", {...choices, items: [], url: "/bizapp/action-3", path,
        help: "To rename a cost or switch one off, use"}, []);
    expect(admin.target.textContent.includes(choices.empty)).toBe(true);
    expect(admin.target.querySelector("a").textContent).toBe(path);
});

test("a yearly claim limit needs its own tick and opens Expense settings", async () => {
    const link = {label: "Expenses › Settings › Yearly claim limits",
        action: "pb_expenses_hub.action_pb_expenses_hub", context: {pb_lens: "workspace_settings"}};
    const row = draft(1, {pack: "claim_year_limits", link,
        before_lines: [["Meals · 2028", "No limit"]], after_lines: [["Meals · 2028", "SGD 1,200"]],
        confirmations: [{code: "limits", message: "Staff see this limit at once."}]});
    const ui = await openReview([row]);
    await check();
    expect(".cs-time-review").toHaveText(/SGD 1,200/);
    expect(".cs-draft-check button:contains('Confirm')").not.toBeEnabled();
    let target;
    ui.action = {doAction: async (action, options) => { target = [action, options.additionalContext]; }};
    await control("Open in settings").click();
    expect(target).toEqual([link.action, link.context]);
});

test("changing the company currency requires a fresh amount", () => {
    const form = timeForm("claim_year_limits", {year: 2028, currency: "SGD", digits: 2, kinds: {7: "Meals"},
        titles: ["Kind of expense", "Year", "Yearly limit"], limits: [], fixed: "Another currency",
        reenter: "Enter a new amount in SGD", add: "Add a limit"},
        [{year: 2028, currency: "USD", kind: 7, name: "Meals", amount: 100}]);
    expect(form.box("amount").disabled).toBe(true);
    expect(form.read()[0].currency).toBe("USD");
    form.target.querySelector(".cs-leave-row button").click();
    expect(form.box("amount").disabled).toBe(false);
    expect(form.read()[0]).toEqual({year: 2028, kind: 7, name: "Meals", currency: "SGD", amount: ""});
});

const setupLabels = {
    pick: "Choose one", fullName: "Full name or email", secretHint: "Never type a password or a key here.",
    keepValue: "Keep as it is", keepHelp: "Leave optional boxes blank to keep the current details.",
    addMember: "Add another person", remove: "Remove", remove_row: "Remove row %s", add: "Add another",
    country: "Country", clearDates: "Remove the away dates", taskName: "Task name", taskType: "Type of task",
    taskOwner: "Who does it", taskDays: "Days from the start date", taskHelp: "Use 0 for the first day.",
    moveUp: "Move up", moveDown: "Move down", scoreTotal: "Total out of 100",
};

function setupForm(name, steps, value = {}, initial = {}) {
    const target = document.createElement("div");
    getFixture().append(target);
    const controls = setupControl(target, {setup_form: name, steps, value, initial}, setupLabels, () => {});
    const warning = document.createElement("small");
    warning.className = "cs-secret-hint";
    warning.textContent = setupLabels.secretHint;
    target.prepend(warning);
    watchSecretHint(target, warning);
    function set(field, text) {
        field.value = text;
        field.dispatchEvent(new Event("input", {bubbles: true}));
    }
    return {target, set, read: () => Object.fromEntries(controls.map(([step, read]) => [step.id, read()]))};
}

test("setup forms keep related settings together and clear hidden answers", () => {
    const yesNo = {yes: "Yes", no: "No"};
    const policy = setupForm("policy_questions", [
        {id: "on", question: "Ask about policies", control: "one", choices: yesNo},
        {id: "person_day", question: "Per person", control: "number", choices: {min: 0, max: 1000, whole: true}},
        {id: "company_day", question: "Per company", control: "number", choices: {min: 0, max: 100000, whole: true}},
    ], {on: true, person_day: 0, company_day: 7});
    expect(policy.read().person_day).toBe("0");
    policy.set(policy.target.querySelector("select"), "no");
    expect(policy.target.querySelectorAll("[hidden] input").length).toBe(2);
    expect(policy.read()).toEqual({on: "no", person_day: "", company_day: ""});
    const date = setupForm("review_date", [
        {id: "cycle", question: "Goal year", control: "one", choices: {37: "Example year"}},
        {id: "reveal", question: "When", control: "one", choices: {date: "On a date", manager_done: "When ready"}},
        {id: "reveal_date", question: "Date", control: "date", choices: {}},
    ], {cycle: "37", reveal: "manager_done", reveal_date: false});
    expect(date.target.querySelector("[hidden] input").type).toBe("date");
    date.set(date.target.querySelectorAll("select")[1], "date");
    date.set(date.target.querySelector("input"), "2031-02-01");
    expect(date.read().reveal_date).toBe("2031-02-01");
    expect(date.target.textContent.includes("37")).toBe(false);
    const actions = setupForm("payai_actions", [
        {id: "look", question: "Look up details", control: "one", choices: yesNo},
        {id: "prepare", question: "Prepare changes", control: "one", choices: yesNo},
    ], {prepare: false});
    expect(actions.read()).toEqual({look: "", prepare: "no"});
    expect(actions.target.querySelector(".cs-leave-selected").textContent).toBe(setupLabels.keepValue);
});

test("review percentages show the running total and free text stays plain", () => {
    const scores = setupForm("review_scores", ["goals", "skills", "questions"].map(id => ({
        id, question: id, control: "number", choices: {min: 0, max: 100, whole: true},
    })), {goals: 50, skills: 30, questions: 19});
    expect(scores.target.querySelector(".cs-secret-hint").hidden).toBe(true);
    expect(scores.target.querySelector("output").textContent).toBe("Total out of 100 · 99");
    scores.set(scores.target.querySelector("input"), "51");
    expect(scores.target.querySelector("output").textContent).toBe("Total out of 100 · 100");
    for (const control of ["text", "emails"]) {
        const form = setupForm("joining_papers", [{id: "place", question: "Where", control, choices: {}}],
            {place: "<b>Example</b>"});
        expect(form.target.querySelector("b")).toBe(null);
        expect(form.target.querySelector("small").hidden).toBe(false);
        expect(form.target.querySelector("small").textContent).toBe(setupLabels.secretHint);
        expect(form.read().place).toBe("<b>Example</b>");
    }
});

test("one warning follows visible written answers and skips searches and short fields", async () => {
    const stage = document.createElement("div");
    getFixture().append(stage);
    stage.innerHTML = `<small></small><input type="text" data-box="reminder_offset_days">
        <input type="search" placeholder="Find a request"><input type="text" placeholder="Task name">
        <div class="cs-answer-row"><input type="text" data-key="amount" inputmode="decimal">
            <input type="text" data-key="0" hidden></div><textarea disabled></textarea>`;
    const hint = stage.querySelector("small");
    const observer = watchSecretHint(stage, hint);
    expect(hint.hidden).toBe(true);
    const cell = stage.querySelector('[data-key="0"]');
    const words = stage.querySelector("textarea");
    cell.hidden = words.disabled = false;
    await Promise.resolve();
    expect(hint.hidden).toBe(false);
    expect(hint.nextElementSibling).toBe(cell);
    cell.remove();
    await Promise.resolve();
    expect(hint.nextElementSibling).toBe(words);
    words.readOnly = true;
    await Promise.resolve();
    expect(hint.hidden).toBe(true);
    observer.disconnect();
});

test("the approval name box keeps resolved people and supports explicit empty choices", () => {
    for (const multiple of [false, true]) {
        const form = setupForm(multiple ? "budget_people" : "ask_hr_owner", [{
            id: "person", question: "Who", control: multiple ? "people" : "person",
            choices: {names: {123: "Example Person"}, empty: multiple ? "No extra people" : "Shared list"},
        }], {person: multiple ? [123] : 123});
        const name = form.target.querySelector("input[type=text]");
        expect(name.value).toBe("Example Person");
        expect(form.read().person).toEqual(multiple ? [123] : 123);
        form.set(name, "new@example.invalid");
        expect(form.read().person).toEqual(multiple ? ["new@example.invalid"] : "new@example.invalid");
        form.target.querySelector("input[type=checkbox]").click();
        expect(form.read().person).toEqual(multiple ? [] : false);
    }
});

test("hiring keeps country names, two dates and an explicit way to clear both", () => {
    const choices = {countries: {5: "Example country"}, available: {81: "Another country"},
        fallback: "All other countries", add_country: "Add a country", names: {25: "Example Person"},
        recruiter: "Recruiter", lead: "Talent lead", standin: "Stand-in", start: "First day", end: "Last day", remove: "Remove"};
    const row = {country: 81, recruiter: 25, lead: false, standin: 25, start: "2031-02-01", end: "2031-02-04"};
    const form = setupForm("hiring_people", [{id: "rows", control: "hiring_people", choices}], {rows: [row]});
    expect(form.target.querySelector(".cs-leave-selected").textContent).toBe("Another country");
    expect(form.target.querySelectorAll("input[type=date]").length).toBe(2);
    expect(form.target.querySelector(".cs-secret-hint").hidden).toBe(true);
    expect(form.read().rows).toEqual([row]);
    form.target.querySelector('[data-box="standin"]').click();
    expect(form.target.querySelectorAll("input[type=date]:disabled").length).toBe(2);
    expect(form.read().rows[0]).toEqual({...row, standin: "remove", start: "remove", end: "remove"});
    form.target.querySelector('[data-box="standin"]').click();
    expect(form.read().rows).toEqual([row]);
    form.set(form.target.querySelector("select"), "all");
    expect(form.read().rows[0].country).toBe(false);
});

test("joining task placeholders stay intact behind the words shown to the client", () => {
    const row = {id: 1, kind: "todo", owner: "hr", title: "Ask {manager} to meet {name}", days: -1};
    const taskWords = {"{manager}": "the manager", "{name}": "the new joiner"};
    const form = setupForm("joining_list", [{id: "rows", control: "joining_list",
        choices: {taskWords, kinds: {todo: "Task"}, owners: {hr: "HR"}, min: -120, max: 30}}], {}, {rows: [row]});
    const title = form.target.querySelector('[data-box="title"]');
    expect(title.value).toBe("Ask the manager to meet the new joiner");
    form.set(form.target.querySelector('[data-box="days"]'), "-10");
    expect(form.read().rows[0]).toEqual({...row, days: -10});
    form.set(title, "Ask the manager to welcome the new joiner");
    expect(form.read().rows[0].title).toBe("Ask {manager} to welcome {name}");
});

test("a translated joining task keeps its stored title through a date edit", () => {
    const row = {id: 1, kind: "buddy", owner: "manager", title: "Ask {manager} to name a buddy", days: -10};
    const choices = {kinds: {buddy: "Buddy"}, owners: {manager: "Manager"}, min: -120, max: 30,
        taskTitles: {[row.title]: "Minta {manager} menunjuk pendamping"}, taskWords: {"{manager}": "manajer"}};
    const form = setupForm("joining_list", [{id: "rows", control: "joining_list", choices}], {}, {rows: [row]});
    expect(form.target.querySelector('[data-box="title"]').value).toBe("Minta manajer menunjuk pendamping");
    form.set(form.target.querySelector('[data-box="days"]'), "-2");
    expect(form.read().rows).toEqual([{...row, days: -2}]);
    const title = form.target.querySelector('[data-box="title"]');
    const original = title.value;
    form.set(title, "Custom task");
    expect(form.read().rows[0].title).toBe("Custom task");
    form.set(title, original);
    expect(form.read().rows[0].title).toBe(row.title);
    form.set(title, original + "!");
    expect(form.read().rows[0].title).toBe("Minta {manager} menunjuk pendamping!");
});

test("only untouched words from the joining template remain placeholders", () => {
    const row = {id: 1, kind: "buddy", owner: "manager", title: "Minta {manager} menunjuk pendamping", days: -10};
    const choices = {kinds: {buddy: "Buddy"}, owners: {manager: "Manager"}, min: -120, max: 30,
        taskWords: {"{manager}": "manajer"}};
    const form = setupForm("joining_list", [{id: "rows", control: "joining_list", choices}], {}, {rows: [row]});
    const title = form.target.querySelector('[data-box="title"]');
    form.set(title, "Minta manajer menunjuk pendamping dan manajer HR");
    expect(form.read().rows[0].title).toBe("Minta {manager} menunjuk pendamping dan manajer HR");
    title.select();
    title.dispatchEvent(new Event("beforeinput", {bubbles: true}));
    form.set(title, "Minta manajer HR");
    expect(form.read().rows[0].title).toBe("Minta manajer HR");
});

test("course reminders ask for delays only when switched on", () => {
    const form = setupForm("course_reminders", [
        {id: "reminders", control: "one", choices: {yes: "Yes", no: "No"}},
        ...["manager_days", "hr_days"].map(id => ({id, control: "number", choices: {min: 0}})),
    ], {reminders: true, manager_days: 2, hr_days: 5});
    form.set(form.target.querySelector("select"), "no");
    expect(form.target.querySelectorAll("[data-time-step][hidden]").length).toBe(2);
    form.set(form.target.querySelector("select"), "yes");
    expect(form.read()).toEqual({reminders: "yes", manager_days: "2", hr_days: "5"});
});

test("kept and already empty fields stay unchanged and a new item has a Before value", () => {
    allowTranslations();
    const rows = SetupReview.prototype.comparison.call({state: {}}, {
        kind: "draft", pack: "company_details", unchanged: [0, 1],
        before_lines: [["Email", "kept@example.invalid"], ["Website", "Not set yet"]],
        after_lines: [["Email", "Keep as it is"], ["Website", "Remove"], ["Phone", "654321"]],
    });
    expect(rows.map(row => row.changed)).toEqual([false, false, true]);
    expect(String(rows[2].before)).toBe("Not set yet");
});

test("a removed joining task has an explicit result", () => {
    allowTranslations();
    const rows = SetupReview.prototype.comparison.call({state: {}}, {pack: "joining_list",
        before_lines: [["Prepare desk", "HR"]], after_lines: []});
    expect(String(rows[0].after)).toBe("Removed");
});

test("joining tasks keep the original kind and edited title when moved", async () => {
    const rows = ["Prepare a desk", "Get a pass"].map((title, i) => ({id: i + 1, kind: "todo", owner: "hr", title, days: i - 1}));
    const form = setupForm("joining_list", [{id: "rows", control: "joining_list",
        choices: {kinds: {todo: "Task"}, owners: {hr: "HR"}, min: -120, max: 30}}], {}, {rows});
    expect(form.target.querySelector('[data-box="kind"]').disabled).toBe(true);
    form.set(form.target.querySelector('[data-box="title"]'), "Check the desk");
    form.target.querySelector(".cs-controls button:last-child").click();
    expect(form.read().rows).toEqual([rows[1], {...rows[0], title: "Check the desk"}]);
    expect(rows[0].title).toBe("Prepare a desk");
    await Promise.resolve();
    expect(form.target.querySelector(".cs-secret-hint").hidden).toBe(true);
    expect(form.target.querySelectorAll(".cs-secret-hint").length).toBe(1);
});

for (const [pack, code, message] of [
    ["payai_actions", "action", "This starts at once for everyone in Example office."],
    ["review_date", "show-2", "2 finished reviews can be read by their employees straight away. Undo cannot hide them again."],
    ["country_courses", "auto-vn-3", "Vietnam — 3 rules will assign courses automatically from tomorrow."],
    ["interview_rules", "notes", "Notes shared earlier can be read again by the people they were shared with."],
    ["hiring_people", "roles", "This recruiter can open and edit new roles, including confidential roles, and read their offers."],
]) {
    test(`the ${pack} comparison needs every tick before saving`, async () => {
        const confirmations = [{code, message}];
        if (pack === "interview_rules") {
            confirmations.push({code: "site-example", message: "This also changes the setting for Example East, Example West."});
        }
        const row = draft(1, {pack, setup_form: true, confirmations});
        let sent;
        onRpc("pb.cs.plan", "change_review", ({args}) => {
            sent = args[3];
            return review([{...row, kind: "updated", confirmations: []}]);
        });
        const ui = await openReview([row]);
        expect(ui.selectable).toEqual([]);
        await check();
        expect(".cs-time-review .cs-leave-header").toHaveText(/Before.*After/s);
        const save = ".cs-draft-check button:contains('Confirm and save to settings')";
        expect(".cs-ack").toHaveCount(confirmations.length);
        for (const [index, warning] of confirmations.entries()) {
            expect(save).not.toBeEnabled();
            const label = document.querySelectorAll(".cs-ack")[index];
            expect(label.textContent.trim()).toBe(warning.message);
            label.querySelector("input").click();
            await animationFrame();
        }
        expect(save).toBeEnabled();
        await contains(save).click();
        expect(sent).toEqual({confirm: confirmations.map(item => item.code)});
    });
}

test("a missing role allows sending the answer back without saving settings", async () => {
    const blocked = "Only the talent lead can save this.";
    const ui = await openReview([draft(1, {setup_form: true, pack: "review_scores", blocked,
        read_only: true, can_send_back: true, before_lines: [], summary: "Example year · Goals 50%"})]);
    await check();
    expect(ui.selectable).toEqual([]);
    expect(".cs-draft-check").toHaveText(/Only the talent lead can save this/);
    expect(".cs-time-review .cs-time-after").toHaveText(/Example year/);
    expect(".cs-draft-item input, .cs-draft-check .pbgs-btn--pri").toHaveCount(0);
    expect(".cs-draft-check .cs-return-reason textarea").toHaveCount(1);
    expect(".cs-draft-check button:contains('Send back to the client')").toHaveCount(1);
});

test("suppliers and the staff wall have only their settings link", async () => {
    const rows = ["Suppliers", "Staff wall"].map((name, i) => draft(i + 1, {
        name, kind: "manual", question: i + 1, settings_note: true, pack: false, read_only: true,
        link: {label: "Open in settings", action: "sample.settings"},
    }));
    const ui = await openReview(rows);
    expect(ui.selectable).toEqual([]);
    expect(".cs-table button:contains('Open in settings')").toHaveCount(2);
    expect(".cs-table button, .cs-table input, .cs-table a").toHaveCount(2);
});

test("the PayAI decision warning leads to settings without allowing a save", async () => {
    const blocked = "PayAI is already allowed to decide here. Turn that on or off in PayAI settings first.";
    const link = {label: "Settings", action: "sample.settings", context: {pb_lens: "payai_can_act"}};
    const ui = await openReview([draft(1, {pack: "payai_actions", setup_form: true, blocked, link})]);
    await check();
    expect(ui.selectable).toEqual([]);
    expect(".cs-draft-check").toHaveText(/PayAI is already allowed to decide here/);
    expect(".cs-ack").toHaveCount(0);
    expect(".cs-draft-check button:contains('Confirm and save')").toHaveCount(0);
    let target;
    ui.action = {doAction: async (action, options) => { target = [action, options.additionalContext]; }};
    await control("Open in settings").click();
    expect(target).toEqual([link.action, link.context]);
});

test("the HR inbox warning appears next to the proposed owner", async () => {
    const note = "This person is not in HR, so they will be told about a question but cannot open it.";
    await openReview([draft(1, {pack: "ask_hr_owner", setup_form: true, before_lines: [["Owner", "HR team"]],
        after_lines: [["Owner", "Example Person"], ["", note]]})]);
    await check();
    expect(".cs-time-review").toHaveText(/HR team.*Example Person.*cannot open it/s);
});

test("Start pack Undo uses the company shown in the review", async () => {
    const file = { id: 43, revision: 2, company_id: 17, name: "Team.xlsx" };
    const calls = [];
    const reader = {
        state: { busy: false },
        orm: { call: async (...args) => calls.push(args) },
        load: async () => calls.push("reload"),
    };
    const confirm = window.confirm;
    try {
        window.confirm = () => true;
        await SetupReview.prototype.undoStartFile.call(reader, file);
    } finally {
        window.confirm = confirm;
    }
    expect(calls).toEqual([
        ["pb.cs.plan", "start_pack_action", [43, 2, "undo"], { context: { allowed_company_ids: [17] } }],
        "reload",
    ]);
});

function setPage(extra = {}) {
    return {
        company: "Example company", journey: { steps: [] }, mode: "client", people: [], topics: [],
        total: 3, can_wait: 0, can_edit_sets: true, set_id: 1, set_matches: false,
        sets: [
            { id: 1, name: "Essential", builtin: true, topics: 8, questions: 100, hidden: 1, fits: true },
            { id: 2, name: "Enterprise", builtin: true, topics: 12, questions: 220, hidden: 0 },
        ],
        ...extra,
    };
}

test("Plan asks only when answers will be hidden and updates the selection in place", async () => {
    const calls = [];
    onRpc("pb.cs.plan", "read_plan", () => setPage());
    onRpc("pb.cs.plan", "change_plan", ({ args }) => {
        calls.push(args);
        return setPage({ set_id: args[1], set_matches: true, total: args[1] === 1 ? 100 : 220 });
    });
    await mountWithCleanup(SetupPlan);
    expect(".cs-set-status").toHaveText("Custom mix, started from Essential");
    expect(".cs-set strong").toHaveText("Fits this client's plan");
    await contains(".cs-set button:contains('Essential')").click();
    expect(".cs-sets [role=alert] b + br").toHaveCount(1);
    expect(".cs-sets [role=alert] span").toHaveText("1 answered question will be hidden. Its answer is kept.");
    await contains(".cs-sets button:contains('Cancel')").click();
    expect(calls).toEqual([]);
    await contains(".cs-set button:contains('Essential')").click();
    await contains(".cs-sets button:contains('Apply the set')").click();
    expect(".cs-set [aria-pressed=true] b").toHaveText("Essential");
    expect(".cs-plan aside h2").toHaveText("About 100 questions");
    expect(".cs-set-notice").toHaveText("Essential is in use: 100 questions in 8 topics.");
    await contains(".cs-set button:contains('Enterprise')").click();
    expect(".cs-set-status").toHaveText("Enterprise");
    expect(".cs-set-notice").toHaveText("Enterprise is in use: 220 questions in 12 topics.");
    await contains(".cs-set button:contains('Essential')").click();
    expect(".cs-set-notice").toHaveCount(0);
    expect(calls).toEqual([["apply_set", 1, 1], ["apply_set", 2, false]]);
});

test("Plan can save, rename and remove a mix without a page reload", async () => {
    const calls = [];
    onRpc("pb.cs.plan", "read_plan", () => setPage());
    onRpc("pb.cs.plan", "change_plan", ({ args }) => {
        calls.push(args);
        if (args[0] === "delete_set") return setPage({ set_id: false });
        const item = { id: 3, name: args[2], topics: 8, questions: 99, builtin: false };
        return setPage({ sets: [...setPage().sets, item], set_id: 3, set_matches: true });
    });
    await mountWithCleanup(SetupPlan);
    await contains(".cs-sets button:contains('Save this mix')").click();
    await contains(".cs-sets input").edit("New mix", {confirm: false});
    await contains(".cs-sets [type=submit]").click();
    expect(".cs-set-status").toHaveText("New mix");
    await contains(".cs-set button:contains('Rename')").click();
    await contains(".cs-sets input").edit("Updated mix", {confirm: false});
    await contains(".cs-sets [type=submit]").click();
    expect(".cs-set-status").toHaveText("Updated mix");
    await contains(".cs-set button:contains('Delete')").click();
    await contains(".cs-sets [type=submit]").click();
    expect(".cs-set-status").toHaveText("Custom mix");
    expect(".cs-set").toHaveCount(2);
    expect(calls).toEqual([["save_set", false, "New mix"], ["rename_set", 3, "Updated mix"], ["delete_set", 3, false]]);
});

test("A new sign-in link shows next to its person and goes away with the next change", async () => {
    const people = [{ id: 4, name: "Ari Lake", sent: true }, { id: 5, name: "Kim Moss", sent: false }];
    const calls = [];
    onRpc("pb.cs.plan", "read_plan", () => setPage({ people, can_make_link: true }));
    onRpc("pb.cs.plan", "change_plan", () => setPage({ people, can_make_link: true }));
    onRpc("pb.cs.plan", "new_sign_in_link", ({ args }) => {
        calls.push(args);
        return setPage({ people, can_make_link: true, new_link: { id: 4, name: "Ari Lake", url: "https://example.invalid/a", hours: 24, emailed: false } });
    });
    const ui = await mountWithCleanup(SetupPlan);
    expect(".cs-sent").toHaveCount(1);
    await contains(".cs-sent [aria-label='New sign-in link for Ari Lake']").click();
    expect(calls).toEqual([[4]]);
    expect(".cs-new-link input").toHaveValue("https://example.invalid/a");
    expect(".cs-new-link").toHaveText(/does not send email/);
    await ui.change("main", 4);
    await animationFrame();
    expect(".cs-new-link").toHaveCount(0);
});

test("Only an administrator sees the new sign-in link button", async () => {
    onRpc("pb.cs.plan", "read_plan", () => setPage({ people: [{ id: 4, name: "Ari Lake", sent: true }] }));
    await mountWithCleanup(SetupPlan);
    expect(".cs-sent").toHaveCount(1);
    expect(".cs-sent button").toHaveCount(0);
});

test("Set name errors keep the typed name and return focus", async () => {
    onRpc("pb.cs.plan", "read_plan", () => setPage({
        sets: [{ id: 2, name: "Orchid mix", topics: 9, questions: 103 }],
    }));
    const ui = await mountWithCleanup(SetupPlan);
    ui.orm = { call: async () => { throw { data: { name: "odoo.exceptions.UserError", message: "Choose a different name." } }; } };
    expect(".cs-set-status").toHaveText("Custom mix");
    expect(".cs-set small").toHaveText("9 topics · about 103 questions");
    expect(".cs-set [aria-label='Delete the set Orchid mix']").toHaveCount(1);
    for (const button of [".cs-sets button:contains('Save this mix')", ".cs-set [aria-label='Rename the set Orchid mix']"]) {
        await contains(button).click();
        await contains(".cs-sets input").edit("Taken");
        await contains(".cs-sets [type=submit]").click();
        expect(".cs-sets label [role=alert]").toHaveText("Choose a different name.");
        expect(".cs-sets input").toHaveValue("Taken");
        expect(".cs-sets input").toBeFocused();
        await contains(".cs-sets button:contains('Cancel')").click();
    }
});

test("The Plan has no client permission section when the switch is off", async () => {
    onRpc("pb.cs.plan", "read_plan", () => setPage({}));
    await mountWithCleanup(SetupPlan);
    expect(".cs-plan #cs-apply-mode").toHaveCount(0);
});

test("The team chooses a signed-in manager and can stop permission", async () => {
    const base = { apply_mode: "team", apply_person: false, can_change_apply_mode: true,
        apply_people: [{id: 17, name: "Ari Lake"}] };
    onRpc("pb.cs.plan", "read_plan", () => setPage(base));
    const calls = [];
    onRpc("pb.cs.plan", "change_plan", ({args}) => {
        calls.push(args);
        return setPage({...base, apply_person: args[1], apply_mode: args[2], can_stop: Boolean(args[1])});
    });
    await mountWithCleanup(SetupPlan);
    await contains(".cs-permission button:contains('everyday questions')").click();
    expect(".cs-permission button:contains('Save choice')").toHaveAttribute("disabled");
    await contains(".cs-permission select").select("17");
    await contains(".cs-permission button:contains('Save choice')").click();
    await contains(".cs-permission button:contains('Stop this')").click();
    expect(calls).toEqual([["apply_mode", 17, "everyday"], ["apply_mode", false, "team"]]);
});

test("Managers can see the selected mode without changing it", async () => {
    onRpc("pb.cs.plan", "read_plan", () => setPage({ apply_mode: "all", can_change_apply_mode: false }));
    await mountWithCleanup(SetupPlan);
    expect(".cs-plan [aria-labelledby=cs-apply-mode] button:disabled").toHaveCount(3);
    expect(".cs-plan [aria-labelledby=cs-apply-mode] [aria-pressed=true]").toHaveText("Client's administrator, all questions");
    expect(".cs-permission select").toHaveCount(0);
});

test("The chosen administrator checks one answer and sees the saved count at phone width", async () => {
    let saved = false;
    onRpc("pb.cs.plan", "review_settings", ({args}) => review([
        {id: 7, revision: 3, question_name: "When do you pay staff?", pack: "payday",
            kind: saved ? "updated" : "draft", ...(args[0] === 7 ? {token: "offer",
                before_lines: [["Day", "10"]], after_lines: [["Day", "12"]],
                confirmations: [{code: "0", message: "I checked the pay day"}]} : {})},
        {id: 8, question_name: "Access", kind: "draft", team: true},
    ], {admin: false, manager: true, password: !saved, total: 2}));
    onRpc("pb.cs.plan", "use_answer", ({args, kwargs}) => {
        expect(args).toEqual([7, 3, ["0"], "offer"]);
        expect(kwargs.password).toBe("example");
        saved = true;
        return {saved};
    });
    await mountWithCleanup(SetupReview);
    const root = getFixture().querySelector(".cs-review");
    root.style.width = "390px";
    expect(".cs-manager").toHaveText(/0 of 2 questions are in use/);
    expect(".cs-manager").toHaveText(/The Payobook team will do this one/);
    await contains(".cs-manager button:contains('Check answer')").click();
    expect(".cs-manager button:contains('Use this on our site')").toHaveAttribute("disabled");
    expect(".cs-manager .cs-draft-check").toHaveText(/10.*12/s);
    await contains(".cs-manager .cs-ack input").click();
    await contains(".cs-manager input[type=password]").edit("example");
    expect(root.scrollWidth).toBeLessThan(root.clientWidth + 2);
    await control("Use this on our site").click();
    expect(".cs-manager").toHaveText(/1 of 2 questions are in use/);
    expect(".cs-manager input[type=password]").toHaveCount(0);
});

test("A refused setting change focuses the message after the comparison closes", async () => {
    const message = "This changed while you were reading. Read it again.";
    onRpc("pb.cs.plan", "review_settings", () => review([
        draft(7, {token: "offer", pack: "payday"}),
    ], {admin: false, manager: true, password: false, total: 1}));
    onRpc("pb.cs.plan", "use_answer", () => ({error: message}));
    await mountWithCleanup(SetupReview);
    await contains(".cs-manager button:contains('Check answer')").click();
    await control("Use this on our site").click();
    expect(".cs-draft-check").toHaveCount(0);
    expect(".cs-review [role=alert] span").toHaveText(message);
    expect(".cs-review [role=alert]").toBeFocused();
});

test("A changed review closes the comparison and offers Reload", async () => {
    const message = "This changed while you were reading. Read it again.";
    onRpc("pb.cs.plan", "review_settings", () => review([
        {id: 7, revision: 3, question_name: "When do you pay staff?", pack: "payday",
            kind: "draft", token: "offer", before_lines: [["Day", "10"]], after_lines: [["Day", "12"]],
            can_send_back: true, confirmations: []},
    ], {admin: false, manager: true, password: true, total: 1}));
    onRpc("pb.cs.plan", "change_review", () => ({error: message}));
    await mountWithCleanup(SetupReview);
    await contains(".cs-manager button:contains('Check answer')").click();
    await contains(".cs-manager textarea").edit("Check the date");
    await control("Send back").click();
    expect(".cs-review [role=alert]").toBeFocused();
    expect(".cs-review [role=alert] span").toHaveText(message);
    expect(".cs-review input[type=password]").toHaveCount(0);
    await contains(".cs-review [role=alert] button:contains('Reload')").click();
    expect(".cs-manager").toHaveCount(1);
});

test("The review can show only settings applied by the client", async () => {
    const label = "Applied by the client: Ari Lake, Jan 1, 2027";
    await openReview([draft(1, { kind: "updated", client_application: label }), draft(2, { kind: "updated" })]);
    expect(".cs-settings-table tbody tr").toHaveCount(2);
    await contains("button:contains('Applied by the client')").click();
    expect(".cs-settings-table tbody tr").toHaveCount(1);
    expect(".cs-settings-table tbody").toHaveText(/Applied by the client: Ari Lake/);
    await contains("button:contains('Applied by the client')").click();
    expect(".cs-settings-table tbody tr").toHaveCount(2);
});

test("Viewers see the question sets without edit controls", async () => {
    onRpc("pb.cs.plan", "read_plan", () => setPage({ readonly: true, can_edit_sets: false }));
    await mountWithCleanup(SetupPlan);
    expect(".cs-sets button:disabled").toHaveCount(2);
    expect(".cs-sets button:enabled").toHaveCount(0);
});
