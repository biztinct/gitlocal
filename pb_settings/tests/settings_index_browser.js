// Run in Chrome on a populated People settings page in an isolated clone.
// The fixture supplies sources for the letters, checklists and journeys.
async function checkSettingsIndex({ live, sources }) {
    const root = document.querySelector(".pbsf");
    function check(value, message) {
        if (!value) throw new Error(message);
    }
    function buttons(selector) { return [...root.querySelectorAll(selector)]; }
    async function render() {
        await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    }
    async function waitFor(predicate, message) {
        const until = performance.now() + 8000;
        while (!predicate() && performance.now() < until) await render();
        check(predicate(), message);
    }
    check(root, "Settings must be open");
    const chips = () => buttons(".pbsf-filters button");
    const rail = () => buttons(".pbgs-step .pbsf-state");
    const tally = [];
    const strip = root.querySelector(".pbsf-strip");
    check(Boolean(strip) === !live, "Readiness visibility");
    check(!buttons("button").some(b => ["First time", "Later on"].includes(b.textContent.trim())),
        "One settings list");
    if (strip) {
        check(strip.querySelector("progress"), "Readiness progress");
        const next = strip.querySelector("button");
        const expected = next.textContent.trim().replace(/^Next: /, "");
        next.click();
        await render();
        await waitFor(() => root.querySelector("[aria-current=step] b")?.textContent === expected, "Next needed step");
    }
    for (const chip of chips()) {
        const count = Number(chip.textContent.trim().match(/\d+$/)?.[0]);
        chip.click();
        await render();
        check(chip.getAttribute("aria-pressed") === "true", "Selected filter");
        check(rail().length === count, "Count for " + chip.textContent);
        tally.push(chip.textContent.trim());
    }
    chips()[0].click();
    await render();
    const input = root.querySelector('input[type="search"]');
    input.value = "orchid-no-such-setting";
    input.dispatchEvent(new Event("input", { bubbles: true }));
    await render();
    check(root.querySelector(".pbsf-nohit") && !rail().length, "Search empty state");
    input.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    await render();
    check(input.value === "" && rail().length === 6, "Restore six steps");
    const titles = rail().map(dot => dot.closest("button").querySelector("b").innerText);
    for (const title of titles) {
        const row = () => buttons(".pbgs-step").find(b => b.querySelector("b")?.innerText === title);
        await waitFor(() => row() && !row().disabled, "Ready to open " + title);
        const step = row();
        step.click();
        await render();
        await waitFor(() => row()?.getAttribute("aria-current") === "step", "Open " + title);
        const line = root.querySelector(".pbsf-source")?.textContent.trim();
        check(line, "Source for " + title);
        if (sources?.[title]) check(line.includes(sources[title]), "Recorded source for " + title);
    }
    check(!/\bodoo\b/i.test(root.innerText), "Product wording");
    return tally;
}
