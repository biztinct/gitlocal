(() => {
    "use strict";
    const page = document.querySelector(".cs-doc");
    if (!page) return;
    const find = selector => page.querySelector(selector);
    const all = selector => Array.from(page.querySelectorAll(selector));
    const kind = page.dataset.kind;
    const rail = find(".pbgs-steps");
    if (rail.scrollWidth > rail.clientWidth) {
        rail.scrollLeft = Math.max(0, find(".is-cur").offsetLeft - 20);
    }
    const readOnly = page.dataset.live === "1";
    const fail = reason => {
        find("[data-reason]").textContent = reason || find("[data-fallback]").textContent;
        find("[data-error]").hidden = false;
    };
    async function post(endpoint, values) {
        const data = new FormData();
        data.set("csrf_token", find("[name=csrf_token]").value);
        for (const [key, value] of Object.entries(values)) data.set(key, value);
        try {
            const response = await fetch("/client-setup/" + endpoint, { method: "POST", body: data });
            const result = await response.json();
            if (response.ok && result.ok) {
                find("[data-error]").hidden = true;
                return result;
            }
            fail(result.error);
        } catch {
            fail();
        }
        return null;
    }
    let busy = false;
    async function once(action) {
        if (busy || readOnly) return;
        busy = true;
        page.setAttribute("aria-busy", "true");
        try { await action(); }
        finally {
            busy = false;
            page.removeAttribute("aria-busy");
        }
    }
    if (!kind) {
        const filters = { section: "all", from: "all", show: "all" };
        const writer = find("[data-write]");
        const sections = all("[data-area]").map(section => ({
            section, rows: Array.from(section.querySelectorAll(".cs-line")),
        }));
        function filter(key, value) {
            filters[key] = value;
            for (const button of all("[data-" + key + "]")) {
                const active = button.dataset[key] === value;
                button.setAttribute("aria-pressed", String(active));
                if (key === "section") button.classList.toggle("is-cur", active);
            }
            const narrowed = filters.from !== "all" || filters.show !== "all";
            let visible = 0;
            for (const {section, rows} of sections) {
                const selected = filters.section === section.dataset.area;
                let count = 0;
                for (const row of rows) {
                    row.hidden = (filters.from !== "all" && !row.dataset.fromKeys.split(" ").includes(filters.from)) ||
                        (filters.show !== "all" && row.dataset.outcome !== filters.show);
                    if (!row.hidden) count++;
                }
                section.hidden = selected ? narrowed && !count : filters.section !== "all" || !count;
                if (!section.hidden) visible += count;
            }
            find("[data-none]").hidden = visible > 0 || !narrowed;
            if (find("[data-empty]")) find("[data-empty]").hidden = filters.section !== "all" || narrowed;
            if (find("[data-any]")) find("[data-any]").hidden = filters.section !== "all" || visible > 0;
        }
        filter("section", "all");
        async function submit(values) {
            await once(async () => {
                const saved = await post("document", { token: page.dataset.token, ...values });
                if (saved) location.reload();
            });
        }
        writer.addEventListener("submit", event => {
            event.preventDefault();
            submit({ ...Object.fromEntries(new FormData(writer)), action: writer.dataset.write,
                number: writer.dataset.number || "" });
        });
        page.addEventListener("click", event => {
            const button = event.target.closest("button");
            if (!button || writer.contains(button)) {
                if (button?.hasAttribute("data-cancel")) writer.hidden = true;
                return;
            }
            for (const key of Object.keys(filters)) {
                if (key in button.dataset) {
                    filter(key, button.dataset[key]);
                    if (key === "section") find("main").scrollIntoView({block: "start"});
                    return;
                }
            }
            const { toggle, action, jump } = button.dataset;
            const line = button.closest(".cs-line");
            if (action === "accept" && button.dataset.revision) {
                button.hidden = true;
                button.nextElementSibling.hidden = false;
                button.nextElementSibling.querySelector("[data-keep-answer]").focus();
                return;
            }
            const prompt = button.closest("[data-replace-answer]");
            if (prompt) {
                const accept = prompt.previousElementSibling;
                prompt.hidden = true;
                accept.hidden = false;
                accept.focus();
                if (button.hasAttribute("data-replace")) {
                    submit({action: "accept", number: line.dataset.number, replace: "1",
                        answer_revision: accept.dataset.revision});
                }
                return;
            }
            if (jump) {
                for (const key of Object.keys(filters)) filter(key, "all");
                const target = all(".cs-line").find(row => row.dataset.number === jump);
                target.scrollIntoView({block: "center"});
                target.querySelector(".cs-tag").focus();
                if (target.querySelector(".cs-copy").hidden) target.querySelector(".cs-tag").click();
            } else if (toggle === "quote") {
                const detail = line.querySelector(".cs-copy");
                detail.hidden = !detail.hidden;
                for (const tag of line.querySelectorAll(".cs-tag")) tag.setAttribute("aria-expanded", String(!detail.hidden));
            } else if (toggle) {
                writer.reset();
                writer.hidden = false;
                writer.dataset.write = toggle;
                writer.dataset.number = line?.dataset.number || "";
                find("[data-extra]").hidden = toggle !== "add";
                if (toggle === "add") {
                    const section = button.closest("[data-area]");
                    if (section) writer.elements.area.value = section.dataset.area;
                }
                if (toggle === "edit") {
                    writer.elements.statement.value = line.querySelector(".cs-statement").firstChild.textContent.trim();
                }
                (line || button).after(writer);
                writer.elements.statement.focus();
            } else if (action) {
                submit({ action, number: line?.dataset.number || "" });
            }
        });
        const area = location.hash.match(/^#new-(\d+)$/)?.[1];
        if (area && !readOnly && Array.from(writer.elements.area.options).some(opt => opt.value === area)) {
            filter("section", area);
            find('[data-area="' + area + '"] [data-toggle="add"]')?.click();
            writer.elements.kind.value = "todo";
            history.replaceState(null, "", location.pathname + location.search);
        }
        return;
    }
    if (readOnly) return;
    const editor = find("#cs-editor");
    let dirty = false;
    let saving = null;
    let timer;
    async function flush() {
        clearTimeout(timer);
        if (saving) await saving;
        if (!dirty) return true;
        if (saving) return flush();
        dirty = false;
        saving = post("collect", { kind, item: editor.dataset.item || 0, revision: editor.dataset.revision,
            name: find("[data-title]").value, body: editor.dataset.html });
        const result = await saving;
        saving = null;
        if (!result) {
            dirty = true;
            find("[data-saving]").hidden = true;
            return false;
        }
        editor.dataset.revision = result.revision;
        editor.dataset.item = result.id;
        history.replaceState(null, "", "?kind=" + kind + "&item=" + result.id);
        if (dirty) return flush();
        find("[data-saving]").hidden = true;
        find("[data-ready]").hidden = false;
        let active = find("main a[aria-current]");
        if (!active) {
            active = document.createElement("a");
            active.setAttribute("aria-current", "page");
            active.className = "pbgs-btn pbgs-btn--sm";
            active.href = location.href;
            find("[data-new]").before(active);
            const response = await fetch(location.href);
            if (response.ok) {
                const updated = new DOMParser().parseFromString(await response.text(), "text/html");
                for (const selector of [".is-cur small", ".pbgs-side small"]) {
                    const label = updated.querySelector(selector);
                    if (label) find(selector).textContent = label.textContent;
                }
            }
        }
        active.textContent = result.name + " · " + result.day;
        return true;
    }
    find("[data-read]")?.addEventListener("click", () => once(async () => {
        if (!(await flush())) return;
        const progress = find("[data-reading]");
        progress.hidden = false;
        const result = await post("read", {});
        progress.hidden = true;
        if (!result) return;
        if (result.warning) {
            // Show the saved outcome and source statuses even when nothing matched.
            const url = new URL(location.href);
            url.hash = "cs-read-summary";
            history.replaceState(null, "", url);
            location.reload();
            return;
        }
        location.assign("?view=document");
    }));
    if (editor) {
        const queue = () => {
            dirty = true;
            find("[data-saving]").hidden = false;
            find("[data-ready]").hidden = true;
            clearTimeout(timer);
            timer = setTimeout(flush, 550);
        };
        editor.addEventListener("page-change", event => {
            editor.dataset.html = event.detail;
            queue();
        });
        find("[data-title]").addEventListener("input", queue);
        editor.upload = file => post("collect", { kind: "picture", file });
        for (const button of all("[data-format]")) {
            button.addEventListener("mousedown", event => event.preventDefault());
            button.addEventListener("click", () => {
                if (!editor.editor) return fail();
                switch (button.dataset.format) {
                    case "bold": editor.editor.command("bold"); break;
                    case "heading": editor.editor.block("h2"); break;
                    case "list": editor.editor.command("insertUnorderedList"); break;
                    case "picture": find("#cs-picture").click(); break;
                }
            });
        }
        find("#cs-picture").addEventListener("change", async event => {
            const file = event.target.files[0];
            if (!file) return;
            const saved = await editor.upload(file);
            event.target.value = "";
            if (saved) editor.editor.insertImage(saved.url, saved.name);
        });
        find("[data-new]").addEventListener("click", () => once(async () => {
            if (!(await flush())) return;
            const result = await post("collect", { kind });
            if (result) location.assign("?kind=" + kind + "&item=" + result.id);
        }));
        for (const a of all("a")) a.addEventListener("click", async event => {
            if (!dirty && !saving) return;
            event.preventDefault();
            if (await flush()) location.assign(a.href);
        });
        find("form").addEventListener("submit", async event => {
            event.preventDefault();
            if (await flush()) event.target.submit();
        });
        window.addEventListener("beforeunload", event => {
            if (dirty || saving) { event.preventDefault(); event.returnValue = ""; }
        });
    }
    const composer = find("[data-composer]");
    if (composer) {
        const send = file => once(async () => {
            if (!composer.reportValidity()) return;
            const values = Object.fromEntries(new FormData(composer));
            if (file) values.file = file;
            if (await post("collect", { kind, ...values })) location.reload();
        });
        composer.addEventListener("submit", event => { event.preventDefault(); send(); });
        find("[data-screenshot]").addEventListener("click", () => find("#cs-screenshot").click());
        find("#cs-screenshot").addEventListener("change", event => {
            if (event.target.files[0]) send(event.target.files[0]);
        });
    }
    const files = find("#cs-files");
    const addFiles = files => once(async () => {
        if (!(await flush())) return;
        for (const file of files) {
            if (!(await post("collect", { kind: "files", file }))) return;
        }
        location.assign("?kind=files");
    });
    find("[data-files]")?.addEventListener("click", () => files.click());
    files.addEventListener("change", event => addFiles(event.target.files));
    document.addEventListener("dragover", event => event.preventDefault());
    document.addEventListener("drop", event => {
        if (event.defaultPrevented || !event.dataTransfer.files.length) return;
        event.preventDefault();
        addFiles(Array.from(event.dataTransfer.files));
    });
})();
