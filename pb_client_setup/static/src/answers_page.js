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
    for (const button of all("[data-view-all]")) button.addEventListener("click", () => questionList.showModal());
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
        const timeout = setTimeout(() => controller.abort(), data.get("action") === "pack_read" ? 90000 : 25000);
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
            for (const status of all('[data-status-id="' + question + '"]')) if (result.status) {
                status.textContent = result.status;
                status.dataset.state = result.state || "answered";
            }
            if (result.worked && find("[data-worked]")) find("[data-worked]").textContent = result.worked.text;
            if (result.summary_item !== undefined && find("[data-understood]")) {
                const summary = find("[data-understood]");
                const item = result.summary_item;
                let line = summary.querySelector('[data-answer-id="' + question + '"]');
                if (item && !line) {
                    line = document.createElement("li");
                    line.dataset.answerId = question;
                    summary.append(line);
                }
                if (item && line) {
                    const content = document.createElement("div");
                    content.className = "cs-understood-content";
                    const heading = document.createElement("b");
                    heading.textContent = item.name;
                    const values = document.createElement("dl");
                    for (const [label, text] of item.lines) {
                        const entry = document.createElement("div");
                        if (label) {
                            const term = document.createElement("dt");
                            term.textContent = label;
                            entry.append(term);
                        }
                        const description = document.createElement("dd");
                        description.textContent = text;
                        entry.append(description);
                        values.append(entry);
                    }
                    content.append(heading, values);
                    const link = document.createElement("a");
                    link.className = "cs-link cs-understood-edit";
                    link.dataset.questionLink = "";
                    link.href = item.href;
                    link.textContent = item.edit_label;
                    line.replaceChildren(content, link);
                    line.dataset.state = item.state;
                } else if (line) line.remove();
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
        if (packEditor && action === "save") return packEditor.flush();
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
    function guidedAnswer(root) {
        const labels = JSON.parse(find("[data-pack-labels]").dataset.labels);
        const content = find("[data-pack-content]");
        const words = find("[data-pack-words]");
        const submit = find("[data-pack-submit]");
        const none = find("[data-pack-none]");
        const change = find("[data-pack-change]");
        const keep = find("[data-pack-keep]");
        let view = JSON.parse(root.dataset.packView);
        let active = view.step;
        let askingPerson = false;
        let requestWords = "";
        let editing = false;
        let reviewingEdit = false;
        let allControls = [];
        let readControl = null;
        let changedControl = false;
        let changedWords = false;
        let busy = false;
        let draftTimer;
        let queue = Promise.resolve(true);

        function element(tag, text, className) {
            const node = document.createElement(tag);
            if (text !== undefined) node.textContent = text;
            if (className) node.className = className;
            return node;
        }
        function button(text, callback) {
            const node = element("button", text, "cs-link");
            node.type = "button";
            node.addEventListener("click", callback);
            return node;
        }
        function heading(text) {
            const node = element("h2", text);
            node.tabIndex = -1;
            content.append(node);
            return node;
        }
        function lines(rows, target = content) {
            const list = element("dl", undefined, "cs-pack-lines");
            for (const [label, value] of rows || []) {
                const row = element("div");
                if (label) row.append(element("dt", label));
                row.append(element("dd", value));
                list.append(row);
            }
            target.append(list);
        }
        function optionText(label) {
            return typeof label === "object" ? label.label : label;
        }
        function labelField(text, field) {
            const label = element("label", text);
            label.append(field);
            return label;
        }
        function input(column, value) {
            const field = element("input");
            field.type = column.type;
            for (const key of ["min", "max", "step"]) {
                if (column[key] !== undefined) field.setAttribute(key, column[key]);
            }
            if (column.type === "checkbox") field.checked = value === true;
            else field.value = value ?? "";
            return field;
        }
        function select(choices, selected) {
            const field = element("select");
            field.append(new Option(labels.pick, ""));
            for (const [key, label] of Object.entries(choices)) {
                field.append(new Option(optionText(label), key, false, key === String(selected)));
            }
            return field;
        }
        function rowEditor(target, columns, rows, initial, maxRows = 600) {
            const entries = element("div", undefined, "cs-pack-rows");
            target.append(entries);
            function appendRow(values) {
                const row = element("div", undefined, "cs-pack-row");
                const fields = columns.map(column => {
                    const field = column.choices ? select(column.choices, values[column.key])
                        : input(column, values[column.key]);
                    row.append(labelField(column.label, field));
                    return [column, field];
                });
                row.read = () => Object.fromEntries(fields.map(([column, field]) =>
                    [column.key, column.type === "checkbox" ? field.checked : field.value]));
                const remove = button(labels.remove, () => {
                    row.remove();
                    nameRemovals();
                    markControl();
                });
                remove.dataset.packRemove = "";
                row.append(remove);
                entries.append(row);
                nameRemovals();
                return fields[0][1];
            }
            function nameRemovals() {
                Array.from(entries.children).forEach((row, index) =>
                    row.querySelector("[data-pack-remove]").setAttribute("aria-label",
                        labels.remove_row.replace("%s", String(index + 1))));
            }
            for (const row of rows ?? initial) appendRow(row);
            target.append(button(labels.add, () => {
                if (entries.childElementCount >= maxRows) return;
                appendRow({}).focus();
                markControl();
            }));
            return () => Array.from(entries.children, row => row.read());
        }
        function describe(step, value) {
            if (value === undefined) return "";
            const choices = step.choices;
            if (step.control === "one") return optionText(choices[value]) || "";
            if (step.control === "several") return value === "all" ? choices.all :
                (Array.isArray(value) ? value.map(key => choices[key]).filter(Boolean).join(", ") : "");
            if (step.control === "ordered") return value.length ? value.map(row => choices.kinds[row.kind]).filter(Boolean).join(" → ") : choices.empty;
            if (step.control === "optional_number") return value === false ? choices.off : String(value);
            if (step.control === "number") return String(value);
            if (step.control === "rows" && Array.isArray(value)) {
                return value.map(row => choices.columns.filter(column => row[column.key] !== undefined && row[column.key] !== "").map(column => `${column.label}: ${row[column.key]}`).join(" · ")).join("\n");
            }
            if (step.control === "rows" && choices.groups) {
                return Object.entries(value).map(([key, rows]) => [
                    choices.groups[key], ...rows.map(row => choices.columns.map(column => {
                        const v = row[column.key];
                        return column.type === "checkbox" ? (v ? column.label : "") : [column.label, v].join(" ");
                    }).filter(Boolean).join(" · "))
                ].join("\n")).join("\n");
            }
            return "";
        }
        function control(step, target) {
            const choices = step.choices;
            const value = view.value[step.id] ?? view.initial[step.id];
            if (step.control === "one" || step.control === "several") {
                const inputs = [];
                const group = element("fieldset", undefined, "cs-pack-choice-group");
                group.append(element("legend", step.question, "cs-pack-legend"));
                target.append(group);
                const multiple = step.control === "several";
                for (const [key, label] of Object.entries(choices)) {
                    const field = element("input");
                    field.type = multiple ? "checkbox" : "radio";
                    field.name = "guided-choice-" + step.id;
                    field.value = key;
                    field.checked = Array.isArray(value) ? value.map(String).includes(key) : String(value) === key;
                    const line = labelField(optionText(label), field);
                    line.className = "cs-pack-choice";
                    line.prepend(field);
                    field.addEventListener("change", () => {
                        if (!multiple || !field.checked) return;
                        for (const other of inputs) {
                            if (other !== field && (key === "all" || other.value === "all")) other.checked = false;
                        }
                    });
                    inputs.push(field);
                    group.append(line);
                }
                return () => {
                    const picked = inputs.filter(field => field.checked).map(field => field.value);
                    return multiple ? (picked.includes("all") ? "all" : picked.map(Number)) : picked[0] || "";
                };
            }
            if (step.control === "number") {
                const field = input({type: "number", ...choices}, value);
                target.append(labelField(step.question, field));
                return () => field.value;
            }
            if (step.control === "optional_number") {
                const mode = select({off: choices.off, extra: choices.extra}, value === false ? "off" : (value ? "extra" : ""));
                mode.options[0].textContent = choices.preserve;
                const number = input({type: "number", min: choices.min}, value || "");
                const line = labelField(choices.label, number);
                line.hidden = mode.value !== "extra";
                mode.addEventListener("change", () => { line.hidden = mode.value !== "extra"; });
                target.append(labelField(step.question, mode), line);
                return () => mode.value === "extra" ? number.value : (mode.value === "off" ? false : null);
            }
            if (step.control === "ordered") {
                return rowEditor(target, [{key: "kind", label: labels.approver, choices: choices.kinds}],
                    Array.isArray(value) ? value : null, [{kind: ""}], choices.max_steps);
            }
            if (!choices.groups) {
                return rowEditor(target, choices.columns, Array.isArray(value) ? value : null, choices.initial);
            }
            const groups = Object.keys(choices.groups).filter(key => key !== "all");
            const shared = value && groups.every(key => value[key] && JSON.stringify(value[key]) === JSON.stringify(value[groups[0]]));
            const groupMode = select({all: choices.groups.all, separate: groups.map(key => choices.groups[key]).join(" / ")},
                value && !value.all && !shared ? "separate" : "all");
            groupMode.remove(0);
            target.append(groupMode);
            groupMode.setAttribute("aria-label", choices.groups.all);
            const groupFields = element("div");
            target.append(groupFields);
            let reads = {};
            let groupValues = shared ? {...value, all: value[groups[0]]} : (value || {});
            function showGroups() {
                groupFields.replaceChildren();
                reads = {};
                for (const key of groupMode.value === "all" ? ["all"] : groups) {
                    const card = element("section", undefined, "cs-pack-group");
                    card.append(element("h3", choices.groups[key]));
                    reads[key] = rowEditor(card, choices.columns, groupValues[key] || groupValues.all || choices.initial, choices.initial);
                    groupFields.append(card);
                }
            }
            groupMode.addEventListener("change", () => {
                const previous = Object.fromEntries(Object.entries(reads).map(([key, read]) => [key, read()]));
                groupValues = {...groupValues, ...previous};
                if (groupMode.value === "separate" && previous.all) {
                    groupValues = Object.fromEntries(groups.map(key => [key, previous.all]));
                } else if (groupMode.value === "all" && !previous.all) {
                    groupValues.all = previous[groups[0]];
                }
                showGroups();
            });
            showGroups();
            return () => Object.fromEntries(Object.entries(reads).map(([key, read]) => [key, read()]));
        }
        function render(focus = true) {
            content.replaceChildren();
            changedControl = changedWords = false;
            words.value = view.draft_words || "";
            readControl = null;
            allControls = [];
            keep.hidden = !view.editing;
            submit.textContent = labels.submit;
            submit.hidden = view.confirmed && !editing;
            change.hidden = view.editing ? !reviewingEdit && !askingPerson : !view.confirmed && !askingPerson && !view.complete;
            none.hidden = true;
            find("[data-pack-words-box]").hidden = view.confirmed || (view.complete && !active && !askingPerson && (!view.editing || reviewingEdit));
            const suggestions = find("[data-pack-suggestions]");
            suggestions.replaceChildren();
            suggestions.hidden = !view.suggestions?.length;
            if (!suggestions.hidden) {
                suggestions.append(element("h3", labels.documents));
                for (const item of view.suggestions) {
                    lines(item.lines, suggestions);
                    suggestions.append(button(labels.use, async () => {
                        if (!await flush()) return;
                        if (view.confirmed && !await send("pack_change", {})) return;
                        await send("pack_suggestion", {id: item.id, revision: item.revision}, afterSubmit);
                    }));
                }
            }
            if (view.sent) content.append(element("p", labels.sent, "cs-copy"));
            if (askingPerson) {
                heading(labels.person);
                words.value = requestWords || view.words;
                submit.textContent = labels.send;
            } else if (view.confirmed && !editing) {
                const status = heading(view.status);
                status.className = "cs-pack-status";
                lines(view.lines);
                const flow = element("ol", undefined, "cs-pack-flow");
                for (const text of [labels.confirmed, labels.draft, labels.saved]) flow.append(element("li", text));
                flow.dataset.saved = String(view.saved);
                content.append(flow);
                const details = element("details");
                details.append(element("summary", labels.see));
                if (view.before_lines?.length) {
                    details.append(element("h3", labels.before));
                    lines(view.before_lines, details);
                }
                details.append(element("h3", view.before_lines?.length ? labels.after : labels.your_answer));
                lines(view.after_lines, details);
                content.append(details);
            } else if (view.editing && !reviewingEdit) {
                active = view.step || view.steps[0];
                for (const step of view.steps.filter(step => step.row === undefined)) {
                    const section = element("section", undefined, "cs-pack-fields cs-pack-group");
                    if (step.question !== find(".pbgs-q h1").textContent) {
                        const title = element("h2", step.question);
                        title.tabIndex = -1;
                        section.append(title);
                    }
                    if (view.steering && step.id === view.step?.id) {
                        section.append(element("p", labels.steer.replace("%s", () => view.words)));
                        none.hidden = false;
                    } else section.append(element("p", step.hint || labels.lead));
                    const read = control(step, section);
                    allControls.push([step, read]);
                    section.addEventListener("focusin", () => { active = step; });
                    section.addEventListener("input", markControl);
                    content.append(section);
                }
            } else {
                for (const part of reviewingEdit ? [] : view.parts) {
                    if (part.id === active?.id) continue;
                    const row = element("div", undefined, "cs-pack-part");
                    const info = element("div");
                    info.append(element("strong", part.question));
                    if (part.summary_lines?.length) lines(part.summary_lines, info);
                    else info.append(element("p", describe(part, view.value[part.id])));
                    row.append(info, button(labels.edit, async () => {
                        if (!await flush()) return;
                        active = part;
                        editing = true;
                        render();
                    }));
                    content.append(row);
                }
                if (!active && view.complete) {
                    heading(labels.review);
                    lines(view.lines);
                    if (view.example) content.append(element("p", view.example, "cs-copy"));
                    for (const step of view.steps.filter(step => !view.editing && step.optional && view.value[step.id] === undefined)) {
                        content.append(button(step.question, () => { active = step; editing = true; render(); }));
                    }
                    submit.textContent = labels.confirm;
                } else if (active) {
                    if (view.parts.length || view.words || editing) content.append(element("strong", labels.follow, "pbgs-eyebrow"));
                    const questionHeading = find(".pbgs-q h1");
                    if (active.question !== questionHeading.textContent || view.parts.length || view.words || editing) {
                        heading(active.question);
                    } else {
                        questionHeading.tabIndex = -1;
                    }
                    const canSteer = view.steering && active.id === view.step?.id &&
                        ["one", "several", "ordered"].includes(active.control);
                    if (canSteer) {
                        content.append(element("p", labels.steer.replace("%s", () => view.words)));
                        none.hidden = false;
                    } else content.append(element("p", active.hint || labels.lead));
                    const fields = element("div", undefined, "cs-pack-fields");
                    readControl = control(active, fields);
                    fields.addEventListener("input", markControl);
                    content.append(fields);
                }
            }
            if (focus) (content.querySelector("h2") || find(".pbgs-q h1")).focus();
        }
        function markControl() {
            changedControl = true;
            if (words.value) {
                words.value = "";
                changedWords = true;
            }
            schedule();
        }
        function schedule() {
            clearTimeout(draftTimer);
            saving(true);
            draftTimer = setTimeout(flush, 400);
        }
        function send(action, data, onSuccess) {
            queue = queue.then(async () => {
                const form = new FormData();
                form.set("action", action);
                form.set("value", JSON.stringify({...data, edit_id: view.edit_id, edit_revision: view.edit_revision}));
                saving(true);
                const result = await request("/client-setup/answers/save", form, () => send(action, data, onSuccess));
                if (result) {
                    view = result.pack_view;
                    if (onSuccess) onSuccess();
                }
                saving(changedControl || changedWords);
                return !!result;
            });
            return queue;
        }
        function stepChanges(step, value) {
            if (step.row !== undefined) {
                const rows = view.value.rows.map((row, index) => {
                    if (index !== step.row) return row;
                    const updated = {...row, [step.id]: value};
                    return updated;
                });
                return {rows};
            }
            return {[step.id]: value};
        }
        function readAll() {
            return Object.assign({}, ...allControls.map(([step, read]) => stepChanges(step, read())));
        }
        function stepsChanged() {
            return allControls.map(([step]) => step.id).join(",") !== view.steps.filter(step => step.row === undefined).map(step => step.id).join(",");
        }
        async function flush() {
            clearTimeout(draftTimer);
            if (busy) return queue;
            if (changedControl && allControls.length && !askingPerson) {
                const changes = readAll();
                changedControl = false;
                if (!await send("pack_edit_many", {changes})) {
                    changedControl = true;
                    return false;
                }
                if (!words.value && changedWords) changedWords = false;
                if (stepsChanged() && !changedControl && !changedWords) render(false);
            } else if (changedControl && readControl && active && !askingPerson) {
                const value = readControl();
                changedControl = false;
                if (value !== undefined && !await send("pack_edit", {changes: stepChanges(active, value)})) {
                    changedControl = true;
                    return false;
                }
            }
            if (changedWords && !askingPerson) {
                changedWords = false;
                if (!await send("pack_words", {words: words.value, step: active?.id})) {
                    changedWords = true;
                    return false;
                }
            }
            return queue;
        }
        function afterSubmit() {
            reviewingEdit = view.editing && view.complete && !view.step && !view.failed_read;
            active = view.step;
            askingPerson = editing = false;
            requestWords = "";
            render();
        }
        words.addEventListener("input", () => { if (!askingPerson) { changedWords = true; schedule(); } });
        submit.addEventListener("click", async () => {
            if (busy) return;
            clearTimeout(draftTimer);
            busy = submit.disabled = true;
            let action, data;
            if (askingPerson) {
                action = "pack_request";
                data = {words: words.value};
            } else if (words.value.trim()) {
                action = "pack_read";
                data = {words: words.value, step: active?.id};
            } else if (allControls.length) {
                action = "pack_submit_many";
                data = {changes: readAll()};
            } else if (active) {
                const value = readControl();
                action = "pack_submit";
                data = {changes: stepChanges(active, value)};
            } else {
                action = "pack_confirm";
                data = {};
            }
            changedControl = changedWords = false;
            const disabled = [...root.querySelectorAll("input,select,textarea,button")].filter(field => !field.disabled);
            disabled.forEach(field => field.disabled = true);
            try {
                if (action === "pack_read" && allControls.length && !await send("pack_edit_many", {changes: readAll()})) return;
                await send(action, data, afterSubmit);
            } finally {
                disabled.forEach(field => field.disabled = false);
                busy = submit.disabled = false;
            }
        });
        none.addEventListener("click", async () => {
            requestWords = words.value || view.words;
            if (!await flush()) return;
            askingPerson = true;
            render();
            words.focus();
        });
        change.addEventListener("click", async () => {
            function startEditing() {
                askingPerson = false;
                reviewingEdit = false;
                editing = true;
                active = view.step || view.steps[0];
                render();
            }
            if (view.confirmed) await send("pack_change", {}, startEditing);
            else startEditing();
        });
        keep.addEventListener("click", async () => {
            if (busy) return;
            busy = submit.disabled = keep.disabled = true;
            clearTimeout(draftTimer);
            changedControl = changedWords = false;
            try {
                await send("pack_keep", {}, afterSubmit);
            } finally {
                busy = submit.disabled = keep.disabled = false;
            }
        });
        find("[data-pack-read-files]")?.addEventListener("click", async event => {
            const button = event.currentTarget;
            if (!await flush()) return;
            const data = new FormData();
            data.set("csrf_token", csrf);
            data.set("question", question);
            data.set("revision", revision);
            button.disabled = true;
            try {
                const response = await fetch("/client-setup/read", {method: "POST", body: data});
                const result = await response.json();
                if (!response.ok || !result.ok || (result.warning && !result.ids?.length)) {
                    return notice(result.error || result.warning || networkMessage, () => button.click());
                }
                location.reload();
            } catch {
                notice(networkMessage, () => button.click());
            } finally {
                button.disabled = false;
            }
        });
        render();
        if (location.hash === "#cs-edit-answer") {
            history.replaceState(history.state, "", location.pathname + location.search);
            if (view.confirmed) change.click();
        }
        return {flush};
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
    const packEditor = find("[data-pack-view]") ? guidedAnswer(find("[data-pack-view]")) : null;
    const note = find("[data-clarification]");
    function noteChanged() {
        return note && note.value !== note.defaultValue;
    }
    async function saveDetails() {
        if (packEditor) return packEditor.flush();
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
    page.addEventListener("click", async event => {
        const link = event.target.closest("[data-question-link], a[href*='logout']");
        if (!link || event.defaultPrevented) return;
        if (!packEditor && !noteChanged() && !dirty && !find("[data-saving]").offsetWidth) return;
        event.preventDefault();
        if (!await saveDetails()) return;
        const target = new URL(link.href);
        if (packEditor && target.hash === "#cs-edit-answer" && target.searchParams.get("question") === question) {
            find("[data-pack-change]").click();
        } else location.assign(link.href);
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
                if (packEditor || find("[data-too-many]")) return location.reload();
                line.textContent = result.name;
                find("[data-files]").append(line);
                event.target.value = "";
            }
            saving(false);
        };
        pending = pending.then(upload);
    });
})();
