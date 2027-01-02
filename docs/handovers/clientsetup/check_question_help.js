// Run in Chrome in the reading copy or in the prototype's Answers tab.
async function checkQuestionHelp() {
    function check(condition, message) {
        if (!condition) throw new Error(message);
    }
    const frame = () => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    const examples = document.querySelector("#examples");
    if (examples) {
        const details = document.querySelector("#details");
        const rows = [...document.querySelectorAll("article")];
        const history = [
            "CM-07", "CM-08", "HI-12", "HI-18", "HI-19", "IN-05", "IN-10", "IN-13", "IN-14",
            "IN-15", "NS-11", "NS-13", "NS-14", "NS-15", "NS-16", "NS-17", "NS-18", "NS-21",
            "NS-22", "NS-23", "NS-24", "NS-26", "NS-27", "NS-28", "NS-29", "NS-31", "OP-04",
            "OP-10", "WS-14", "WS-15", "WS-18", "WS-20", "WS-23", "WS-25",
            "EX-08", "NS-09", "NS-10", "WF-14", "WF-15", "WF-16", "WF-17", "AT-01", "AT-02", "AT-03", "AT-04",
            "WF-25", "NS-01", "NS-04", "NS-05", "NS-06", "NS-07", "NS-08", "NS-25",
            "OP-14", "PY-23", "NS-12", "NS-19", "NS-20", "NS-30", "OP-17", "OP-19", "OP-23", "AR-01", "AR-02", "AP-06", "AP-10", "AP-20", "AP-21", "AP-26", "AP-47", "AP-49", "AP-57"];
        check(document.getElementById("AP-66") && document.getElementById("WF-13")
            && history.every(key => !document.getElementById(key)), "Current questions");
        const panels = kind => [...document.querySelectorAll(`details[data-kind="${kind}"]`)];
        function count(kind) { return panels(kind).filter(item => item.open).length; }
        check(rows.length > 0 && !count("example") && !count("detail"), "Initial state");
        for (const [control, expectedExamples, expectedDetails] of [
            [examples, rows.length, 0], [details, rows.length, rows.length],
            [examples, 0, rows.length], [details, 0, 0],
        ]) {
            control.click();
            check(count("example") === expectedExamples && count("detail") === expectedDetails, "Global choices");
        }
        for (const row of rows) {
            const [ex, info] = row.querySelectorAll("summary");
            ex.click();
            check(ex.parentElement.open && !info.parentElement.open, row.id + " example only");
            info.click();
            check(ex.parentElement.open && info.parentElement.open, row.id + " both");
            ex.click();
            check(!ex.parentElement.open && info.parentElement.open, row.id + " details only");
            info.click();
        }
        const first = rows[0].querySelector("summary");
        first.click();
        await frame();
        check(examples.indeterminate && !details.indeterminate && count("example") === 1, "Mixed checkbox");
        details.click();
        check(count("example") === 1 && count("detail") === rows.length, "Local choice preserved");
        examples.click();
        check(count("example") === rows.length && !examples.indeterminate, "Mixed to all");
        examples.click();
        details.click();
        return rows.length + " questions passed";
    }

    if (!document.querySelector("#v-scope").hidden) {
        const root = document.querySelector("#scope");
        const before = JSON.stringify(A);
        const enabled = Object.keys(A.scope).filter(key => !A.scope[key]);
        for (const key of enabled) root.querySelector(`[data-area="${key}"]`).click();
        const originalArea = JSON.parse(before).qa;
        root.querySelector('[data-help-all="example"]').click();
        let checked = 0;
        for (const area of AREAS) {
            root.querySelector(`[data-qa="${area.id}"]`).click();
            const rows = [...root.querySelectorAll(".plan-question")];
            check(rows.length === area.qs.length, "Plan area " + area.id);
            for (const row of rows) {
                const example = row.querySelector('[data-help-one="example"]');
                const detail = row.querySelector('[data-help-one="detail"]');
                check(example.getAttribute("aria-expanded") === "true", "Global example in Plan");
                detail.click();
                check(detail.getAttribute("aria-expanded") === "true", "Local details in Plan");
                example.click();
                check(detail.getAttribute("aria-expanded") === "true", "Independent Plan controls");
                checked++;
            }
        }
        for (const key of enabled) root.querySelector(`[data-area="${key}"]`).click();
        root.querySelector(`[data-qa="${originalArea}"]`).click();
        check(JSON.stringify(A) === before, "Help must not change Plan data");
        return checked + " Plan rows passed";
    }
    const root = document.querySelector("#ans");
    check(root && !root.closest("[hidden]"), "Open Answers before running this check");
    const initial = JSON.stringify(A);
    const all = kind => root.querySelector(`[data-help-all="${kind}"]`);
    const one = kind => root.querySelector(`[data-help-one="${kind}"]`);
    const visible = kind => !document.getElementById(one(kind).getAttribute("aria-controls")).hidden;
    const originalTopic = A.t;
    const originalApplied = A.applied;
    all("example").click();
    all("detail").click();
    for (const [topic] of TOP) {
        root.querySelector(`[data-t="${topic}"]`).click();
        check(visible("example") && visible("detail"), topic + " global choices");
        one("example").click();
        check(!visible("example") && visible("detail"), topic + " details only");
        one("detail").click();
        check(!visible("example") && !visible("detail"), topic + " neither");
        one("example").click();
        check(visible("example") && !visible("detail"), topic + " example only");
    }
    root.querySelector(`[data-t="${originalTopic}"]`).click();
    check(visible("example") && !visible("detail"), "Local state on return");
    all("example").click();
    // Topic navigation already clears this prototype flag. Help alone must preserve it.
    A.applied = true;
    all("detail").click();
    one("detail").click();
    check(A.applied, "Help must not invalidate an applied answer");
    A.applied = originalApplied;
    check(JSON.stringify(A) === initial, "Answers unchanged");
    return TOP.length + " prototype topics passed";
}
