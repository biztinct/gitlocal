// Run in Chrome against a dedicated test plan with two included questions in one topic.
async function checkPlanHelp() {
    const root = document.querySelector(".cs-plan");
    const first = root?.querySelector(".cs-question");
    if (!first) throw new Error("Open a topic with questions first.");
    const [examples, details] = root.querySelectorAll(".cs-help input");
    const [oneExample, oneDetail] = first.querySelectorAll("button[aria-expanded]");
    const paint = () => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    const verify = (condition, message) => { if (!condition) throw new Error(message); };
    const question = first.firstElementChild.firstElementChild.textContent;
    const tally = root.querySelector("aside h2").textContent;
    for (const [showExamples, showDetails] of [[true, false], [true, true], [false, true], [false, false]]) {
        if (examples.checked !== showExamples) examples.click();
        if (details.checked !== showDetails) details.click();
        await paint();
        for (const row of root.querySelectorAll(".cs-question")) {
            const [example, detail] = row.querySelectorAll(".cs-copy");
            verify(!example.hidden === showExamples && !detail.hidden === showDetails, "Global help choice");
            verify(example.textContent.trim() && detail.textContent.trim(), "Every question has both kinds of help");
        }
    }
    oneExample.click();
    oneDetail.click();
    await paint();
    verify(examples.indeterminate && details.indeterminate, "Mixed state");
    verify(first.querySelectorAll(".cs-copy:not([hidden])").length === 2, "One question shows both");
    const [active, next] = [root.querySelector('.cs-controls[aria-label="Questions in the plan"] [aria-pressed="true"]'),
                            root.querySelector('.cs-controls[aria-label="Questions in the plan"] [aria-pressed="false"]')];
    if (next) {
        next.click();
        await paint();
        active.click();
        await paint();
        const restored = root.querySelector(".cs-question");
        verify(restored.textContent.includes(question) && restored.querySelectorAll(".cs-copy:not([hidden])").length === 2,
               "Help survives a change of topic");
    }
    verify(root.querySelector("aside h2").textContent === tally, "Question count unchanged");
    verify(document.documentElement.scrollWidth <= innerWidth, "No horizontal overflow");
    return { combinations: 4, mixed: true, width: innerWidth };
}

// Assign an existing invented contact, then check the choice after reopening the screen.
async function checkPlanAssignment(topic, person) {
    const root = document.querySelector(".cs-plan");
    const panel = root.querySelector("aside details");
    if (!panel.open) panel.querySelector("summary").click();
    const select = [...panel.querySelectorAll("label")].find(label => label.firstChild.textContent.trim() === topic)?.querySelector("select");
    const option = [...select.options].find(row => row.textContent.trim() === person);
    if (!option) throw new Error("The test contact is missing.");
    select.value = option.value;
    select.dispatchEvent(new Event("change", { bubbles: true }));
    const limit = performance.now() + 8000;
    while (!root.querySelector("aside .cs-row") || ![...root.querySelectorAll("aside .cs-row")].some(row => row.textContent.includes(person))) {
        if (performance.now() > limit) throw new Error("Assignment did not update the summary.");
        await new Promise(resolve => setTimeout(resolve, 80));
    }
    return true;
}
