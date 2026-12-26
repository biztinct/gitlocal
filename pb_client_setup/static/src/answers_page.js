(() => {
    "use strict";
    const page = document.querySelector(".cs-answers");
    if (!page || !page.dataset.question) return;
    const find = selector => page.querySelector(selector);
    const all = selector => Array.from(page.querySelectorAll(selector));
    const question = page.dataset.question;
    const ids = page.dataset.helpKeys.split(",").filter(Boolean);
    const storeKey = ["payobook-setup-help", page.dataset.reader, page.dataset.plan].join(":");
    let help = { example: {}, detail: {} };
    try {
        const saved = JSON.parse(sessionStorage.getItem(storeKey));
        if (saved?.example && saved?.detail) help = saved;
    } catch { /* The session can still use both controls when storage is unavailable. */ }
    function showHelp() {
        for (const kind of ["example", "detail"]) {
            const check = find('[data-help-all="' + kind + '"]');
            const count = ids.filter(id => help[kind][id]).length;
            check.checked = count > 0 && count === ids.length;
            check.indeterminate = count > 0 && count < ids.length;
            for (const button of all('[data-help="' + kind + '"]')) {
                const id = button.closest("[data-help-id]")?.dataset.helpId || question;
                const visible = Boolean(help[kind][id]);
                button.setAttribute("aria-expanded", String(visible));
                document.getElementById(button.getAttribute("aria-controls")).hidden = !visible;
            }
        }
        try { sessionStorage.setItem(storeKey, JSON.stringify(help)); } catch { /* Optional on this device. */ }
    }
    for (const check of all("[data-help-all]")) {
        check.addEventListener("change", () => {
            help[check.dataset.helpAll] = Object.fromEntries(ids.map(id => [id, check.checked]));
            showHelp();
        });
    }
    for (const button of all("[data-help]")) {
        button.addEventListener("click", () => {
            const values = help[button.dataset.help];
            const id = button.closest("[data-help-id]")?.dataset.helpId || question;
            values[id] = !values[id];
            showHelp();
        });
    }
    showHelp();
    if (location.hash === "#cs-guide") {
        window.addEventListener("pageshow", () => requestAnimationFrame(() =>
            find("#cs-guide")?.scrollIntoView({block: "center"})), {once: true});
    }
    const questionList = find(".cs-all-questions");
    find("[data-view-all]").addEventListener("click", () => questionList.showModal());
    find("[data-close-all]").addEventListener("click", () => questionList.close());

    const editor = find(".cs-answer-editor");
    const csrf = find('[name="csrf_token"]').value;
    let revision = Number(page.dataset.revision);
    let dirty = false;
    let timer;
    let pending = Promise.resolve(true);
    let changed = 0;
    let retry;
    const networkMessage = find("[data-network-message]").textContent;
    function notice(message, callback) {
        const box = find("[data-error]");
        find("[data-error-message]").textContent = message || "";
        box.hidden = !message;
        retry = callback;
    }
    function saving(active) {
        find("[data-saved]").hidden = active;
        find("[data-saving]").hidden = !active;
    }
    function value() {
        const kind = editor?.dataset.shape;
        if (kind === "choice") return { choice: find('[name="choice"]:checked')?.value || "", words: find('[name="words"]').value };
        if (kind === "words") return { words: find('[name="words"]').value, confirmed: find('[name="confirmed"]').value === "1",
            statement: find("[data-statement]").textContent };
        if (["list", "rules", "path"].includes(kind)) {
            return { rows: all("[data-rows] .cs-answer-row").map(row =>
                Object.fromEntries([...row.querySelectorAll("[data-key]")].map(field => [field.dataset.key, field.value]))) };
        }
        return {};
    }
    async function request(path, data, onRetry) {
        data.set("csrf_token", csrf);
        data.set("question", question);
        data.set("revision", revision);
        const controller = new AbortController();
        const timeout = setTimeout(() => controller.abort(), 25000);
        try {
            const response = await fetch(path, { method: "POST", body: data, credentials: "same-origin", signal: controller.signal });
            const result = await response.json();
            if (!response.ok || result.error) throw new Error(result.error || networkMessage);
            revision = result.revision;
            if (result.gap && find("[data-gap]")) {
                find("[data-gap]").hidden = !result.gap.text;
                find("[data-gap-text]").textContent = result.gap.text || "";
                Object.assign(find("[data-focus-gap]").dataset, result.gap);
            }
            notice("");
            const status = find('[data-status-id="' + question + '"]');
            if (status && result.status) {
                status.textContent = result.status;
                status.dataset.state = result.state || "answered";
            }
            if (result.worked) find("[data-worked]").textContent = result.worked.text;
            if (result.summary !== undefined) {
                const summary = find("[data-understood]");
                let line = summary.querySelector('[data-answer-id="' + question + '"]');
                if (result.summary && !line) {
                    line = document.createElement("li");
                    line.dataset.answerId = question;
                    summary.append(line);
                }
                if (line && result.summary) {
                    line.textContent = result.summary;
                    line.dataset.state = result.state;
                }
                if (line && !result.summary) line.remove();
                if (find("[data-no-answers]")) find("[data-no-answers]").hidden = summary.childElementCount > 0;
            }
            return result;
        } catch (error) {
            notice(error instanceof TypeError || error.name === "AbortError" || error instanceof SyntaxError
                ? networkMessage : error.message, onRetry);
            return false;
        } finally { clearTimeout(timeout); }
    }
    function save(action = "save") {
        clearTimeout(timer);
        const snapshot = action === "clarify" ? {words: find("[data-clarification]").value} : editor ? value() : {};
        const version = changed;
        pending = pending.then(async () => {
            if (!dirty && action === "save") return true;
            saving(true);
            const data = new FormData();
            data.set("action", action);
            data.set("value", JSON.stringify(snapshot));
            const result = await request("/client-setup/answers/save", data, () => save(action));
            if (result && changed === version) dirty = false;
            saving(dirty);
            return !!result;
        });
        return pending;
    }
    function mark() {
        for (const card of all("[data-found]")) card.hidden = true;
        dirty = true;
        changed++;
        saving(true);
        clearTimeout(timer);
        timer = setTimeout(() => save(), 350);
    }
    function stepFields(row) {
        const kind = row.querySelector('[data-key="kind"]')?.value;
        if (!kind) return;
        for (const el of row.querySelectorAll("[data-step-name]")) el.hidden = kind !== "role" && kind !== "person";
        for (const el of row.querySelectorAll("[data-step-amount]")) el.hidden = kind !== "amount";
    }
    all(".cs-answer-row").forEach(stepFields);
    find("[data-retry]")?.addEventListener("click", () => retry?.());
    editor?.addEventListener("input", event => {
        const field = event.target;
        if (field.closest("[data-pass-panel], [data-found], [data-assist], [data-workbook]") || field.matches("[data-edit-statement], [data-upload]")) return;
        if (field.matches('[name="words"]') && editor.dataset.shape === "words") {
            find('[name="confirmed"]').value = "0";
            find("[data-proposal]").hidden = true;
        }
        if (field.name === "choice") {
            find("[data-other]").hidden = field.value !== "other";
            if (field.value === "other" && find("[data-assist]")) find("[data-assist]").open = true;
        }
        if (field.dataset.key === "kind") stepFields(field.closest(".cs-answer-row"));
        mark();
    });
    editor?.addEventListener("click", event => {
        const remove = event.target.closest("[data-remove-row]");
        if (remove) { remove.closest(".cs-answer-row").remove(); mark(); }
    });
    function appendRow(step) {
        const rows = find("[data-rows]");
        rows.append(find("#cs-new-row").content.cloneNode(true));
        const row = rows.lastElementChild;
        if (step) {
            row.querySelector('[data-key="kind"]').value = step.dataset.stepKind;
            row.querySelector('[data-step-label]').textContent = step.textContent;
            find("[data-add-step]").open = false;
        }
        stepFields(row);
        [...row.querySelectorAll('input:not([type="hidden"]),select,button')].find(el => el.getClientRects().length)?.focus();
        mark();
    }
    find("[data-add-row]")?.addEventListener("click", () => appendRow());
    for (const step of all("[data-step-kind]")) step.addEventListener("click", () => appendRow(step));
    find("[data-use-rows]")?.addEventListener("click", () => { mark(); save(); });
    const note = find("[data-clarification]");
    function noteChanged() {
        return note && note.value !== note.defaultValue;
    }
    async function saveDetails() {
        if (!(await save())) return false;
        if (!noteChanged()) return true;
        const words = note.value;
        if (!(await save("clarify"))) return false;
        note.defaultValue = words;
        return true;
    }
    find("[data-save-note]")?.addEventListener("click", async () => {
        if (await saveDetails()) location.reload();
    });
    for (const button of all("[data-reply]")) button.addEventListener("click", () => {
        find("[data-assist]").open = true;
        note.focus();
        note.setSelectionRange(note.value.length, note.value.length);
    });
    find("[data-focus-gap]")?.addEventListener("click", event => {
        const {field, row} = event.currentTarget.dataset;
        if (field === "words") return find('[name="words"]').focus();
        const rows = all("[data-rows] .cs-answer-row").filter(el =>
            Array.from(el.querySelectorAll("[data-key]")).some(input => input.value.trim()));
        rows[Number(row)]?.querySelector('[data-key="' + field + '"]')?.focus();
    });
    let names = [];
    find("[data-workbook]")?.addEventListener("change", () => find("[data-detected]").hidden = true);
    find("[data-departments]")?.addEventListener("click", async event => {
        const button = event.currentTarget;
        if (!(await save())) return;
        const data = new FormData();
        const select = find("[data-workbook]");
        data.set("source", select.value);
        button.disabled = select.disabled = true;
        find("[data-detected]").hidden = true;
        const result = await request("/client-setup/answers/departments", data);
        button.disabled = select.disabled = false;
        if (result) {
            names = result.names;
            find("[data-names]").textContent = names.join(" · ");
            find("[data-detected]").hidden = false;
        }
    });
    find("[data-use-names]")?.addEventListener("click", async () => {
        const inputs = all('[data-rows] [data-key="0"]');
        const present = new Set(inputs.map(el => el.value.trim().toLowerCase()));
        const extra = names.filter(name => !present.has(name.toLowerCase()));
        const empty = inputs.filter(el => !el.value.trim() && !el.closest(".cs-answer-row").querySelector('[data-key="1"]').value.trim());
        if (inputs.length + extra.length - empty.length > 600) return notice(find("[data-too-many]").textContent);
        for (const name of extra) {
            if (empty.length) empty.shift().value = name;
            else {
                const row = find("#cs-new-row").content.cloneNode(true);
                row.querySelector('[data-key="0"]').value = name;
                find("[data-rows]").append(row);
            }
        }
        find("[data-detected]").hidden = true;
        if (extra.length) { mark(); await save(); }
    });
    async function readWords(button, row) {
        if (!(await saveDetails())) return;
        const data = new FormData();
        data.set("csrf_token", csrf);
        if (row) {
            data.set("item", row.dataset.found);
            data.set("revision", row.dataset.version);
            data.set("action", button.dataset.decision);
            data.set("statement", row.querySelector("[data-reword]").value);
        } else {
            data.set("revision", revision);
            data.set("question", question);
        }
        editor.disabled = true;
        find("[data-assist]").open = true;
        find("[data-working]").hidden = false;
        try {
            const response = await fetch(row ? "/client-setup/proposal" : "/client-setup/read", {method: "POST", body: data});
            const result = await response.json();
            if (!result.ok || (result.warning && !result.ids?.length)) return notice(result.error || result.warning || networkMessage);
            history.replaceState(null, "", location.pathname + location.search + "#cs-guide");
            location.reload();
        } catch {
            notice(networkMessage);
        } finally {
            editor.disabled = false;
            find("[data-working]").hidden = true;
        }
    }
    for (const button of all("[data-decision]")) button.addEventListener("click", () => {
        const row = button.closest("[data-found]");
        if (button.dataset.decision === "reword") {
            const text = row.querySelector("[data-result-text]");
            if (text) text.hidden = true;
            row.querySelector("textarea").hidden = false;
            row.querySelector("[data-decision=accept]").hidden = true;
            button.hidden = true;
            row.querySelector("[data-decision=edit]").hidden = false;
            row.querySelector("textarea").focus();
            return;
        }
        readWords(button, row);
    });
    find("[data-work-out]")?.addEventListener("click", event => {
        if (event.currentTarget.dataset.reader === "connected") return readWords(event.currentTarget);
        const words = find('[name="words"]').value;
        if (!words.trim()) { find('[name="words"]').focus(); return; }
        find("[data-quote] mark").textContent = words;
        find("[data-statement]").textContent = words;
        find("[data-proposal]").hidden = false;
        find("[data-edit-statement]").hidden = true;
        find("[data-edited]").hidden = true;
    });
    find("[data-confirm]")?.addEventListener("click", () => {
        find('[name="confirmed"]').value = "1";
        mark(); save();
    });
    find("[data-edit]")?.addEventListener("click", () => {
        const box = find("[data-edit-statement]");
        box.value = find("[data-statement]").textContent;
        box.hidden = false; find("[data-save-edit]").hidden = false; box.focus();
    });
    find("[data-save-edit]")?.addEventListener("click", () => {
        const box = find("[data-edit-statement]");
        if (!box.value.trim()) return;
        find("[data-statement]").textContent = box.value;
        box.hidden = true; find("[data-save-edit]").hidden = true; find("[data-edited]").hidden = false;
        find('[name="confirmed"]').value = "1";
        mark(); save();
    });
    find("[data-dismiss]")?.addEventListener("click", () => {
        find('[name="confirmed"]').value = "0"; find("[data-proposal]").hidden = true; mark(); save();
    });
    const passPanel = find("[data-pass-panel]");
    const passButton = find("[data-pass]");
    function showPass(open) {
        passPanel.hidden = !open;
        passButton.setAttribute("aria-expanded", String(open));
        (open ? find("[data-pass-person]") : passButton).focus();
    }
    passButton?.addEventListener("click", () => showPass(passPanel.hidden));
    find("[data-pass-cancel]")?.addEventListener("click", () => showPass(false));
    find("[data-pass-person]")?.addEventListener("change", event => {
        find("[data-pass-new]").hidden = Boolean(event.target.value);
    });
    find("[data-pass-send]")?.addEventListener("click", async event => {
        const button = event.currentTarget;
        const recipient = find("[data-pass-person]").value;
        const email = find("[data-pass-email]");
        if (!recipient && !email.reportValidity()) return;
        button.disabled = true;
        try {
            if (!(await saveDetails())) return;
            const data = new FormData();
            data.set("recipient", recipient);
            data.set("name", find("[data-pass-name]").value);
            data.set("email", email.value);
            if (await request("/client-setup/answers/pass", data, () => button.click())) location.reload();
        } finally { button.disabled = false; }
    });
    for (const button of all("[data-action]")) button.addEventListener("click", async () => {
        if (await saveDetails() && await save(button.dataset.action)) location.reload();
    });
    for (const link of all("[data-question-link], a[href*='logout']")) link.addEventListener("click", async event => {
        if (!noteChanged() && !dirty && !find("[data-saving]").offsetWidth) return;
        event.preventDefault();
        if (await saveDetails()) location.assign(link.href);
    });
    find("[data-language]").addEventListener("submit", async event => {
        event.preventDefault();
        if (await saveDetails()) HTMLFormElement.prototype.submit.call(event.target);
    });
    find("[data-upload]")?.addEventListener("change", async event => {
        const file = event.target.files[0];
        if (!file || !(await saveDetails())) return;
        const upload = async () => {
            saving(true);
            const data = new FormData();
            data.set("file", file);
            const result = await request("/client-setup/answers/file", data, upload);
            if (result) {
                const line = document.createElement("li");
                if (find("[data-too-many]")) return location.reload();
                line.textContent = result.name;
                find("[data-files]").append(line);
                event.target.value = "";
            }
            saving(false);
        };
        pending = pending.then(upload);
    });
})();
