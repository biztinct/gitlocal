/** @odoo-module **/

// The saved form contains steps, even when a shortcut was used.
export function approvalChoice(value, options) {
    const {mode, steps, limit} = value;
    if (mode === "steps" && !limit && steps[0]?.who === "manager" && options.who.manager) {
        if (steps.length === 1 && !options.money) return "manager";
        if (steps.length === 2 && steps[1].who === "role" && steps[1].role === "hr_lead" && options.roles.hr_lead) return "hr";
    }
    return mode;
}

// Preview with the server's grammar. Keep the typed string intact for validation on save.
export function moneyPreview(raw, spec, messages, language, positive = false) {
    const {rules, invalid, ambiguous} = messages;
    const {digits, unit} = spec;
    const error = message => ({error: message, text: message});
    const precisionError = () => error(!digits ? messages.noCents : digits === 1 ? messages.oneDecimal
        : messages.decimals.replace("%(digits)s", digits));
    const display = (value, precision = {maximumFractionDigits: digits}) => {
        if (positive && !value) return error(messages.positive);
        const format = new Intl.NumberFormat(language?.replace("_", "-") || undefined, precision);
        return {value, text: unit + " " + format.format(value)};
    };
    // A saved numeric value has no ambiguous punctuation.
    if (typeof raw === "number") {
        if (!Number.isFinite(raw)) return error(invalid);
        if (raw < 0) return error(messages.negative);
        // Approval facts can carry earlier numeric limits. Keep every digit
        // when reopening one, even in a currency now entered as whole units.
        if (spec.currency === true) {
            return raw >= 1e15 ? error(messages.large) : display(raw, {maximumSignificantDigits: 17});
        }
        const places = spec.stored_digits ?? digits;
        const rounded = Number(new Intl.NumberFormat("en-US", {
            useGrouping: false, maximumFractionDigits: places,
        }).format(raw));
        if (spec.claim && rounded >= 10 ** rules.maxDigits) return error(messages.large);
        return display(rounded, {maximumFractionDigits: places});
    }
    if (raw == null) return error(messages.empty);
    if (typeof raw !== "string") return error(invalid);
    if (raw.length > rules.maxLength) return error(messages.large);
    const text = raw.replace(/[\u00a0\u202f]/g, " ").replace(/^[ \t\r\n]+|[ \t\r\n]+$/g, "");
    if (!text) return error(messages.empty);
    if (/^[-−]/.test(text)) return error(messages.negative);
    const matches = pattern => new RegExp("^(?:" + pattern + ")$").exec(text);
    if (digits === 3 && matches(rules.paddedGroup)) return error(messages.ambiguousThree);
    if (digits && matches(rules.ambiguous)) return error(digits === 3 ? messages.ambiguousThree : ambiguous);
    if (!digits && matches(rules.zeroGroup)) return error(messages.noCents);
    for (const pattern of digits ? rules.decimal : [...rules.whole, ...rules.decimal]) {
        const match = matches(pattern);
        if (!match) continue;
        const whole = match[1].replace(/[^0-9]/g, "");
        let fraction = match[2] || "";
        if (!digits && /^0{1,2}$/.test(fraction)) fraction = "";
        if (digits === 3 && fraction.length === 4 && fraction.endsWith("0")) fraction = fraction.slice(0, -1);
        if (whole.length > rules.maxDigits) return error(messages.large);
        if (fraction.length > digits) return precisionError();
        return display(Number(whole + "." + fraction));
    }
    return error(invalid);
}

function moneyHint(input) {
    input.inputMode = "decimal";
    input.addEventListener("input", () => { input.dataset.moneyEdited = "1"; });
    const hint = document.createElement("strong");
    hint.className = "cs-time-amount cs-money-preview";
    hint.setAttribute("aria-live", "polite");
    input.after(hint);
    return hint;
}

function showMoney(input, hint, spec, messages, raw = input.value, positive = false) {
    const preview = moneyPreview(raw, spec, messages, document.documentElement.lang, positive);
    const show = input.value || input.dataset.moneyEdited;
    hint.textContent = show ? preview.text : "";
    input.setAttribute("aria-invalid", String(Boolean(show && preview.error)));
    return preview.value;
}

export function limitHelp(template, raw, spec, language) {
    if (raw === "" || raw == null || !spec) return "";
    // Money reaches the help text only after the shared preview has checked it.
    const value = spec.currency ? raw : Number(raw);
    if (!Number.isFinite(value) || value < 0) return "";
    if (spec.type === "int" && !Number.isInteger(value)) return "";
    const digits = (String(value).split(".")[1] || "").length;
    const format = new Intl.NumberFormat(language || undefined, {maximumFractionDigits: Math.min(20, digits)});
    const amount = n => format.format(n) + " " + spec.unit;
    return template.replace("%(limit)s", () => amount(value)).replace("%(next)s", () => amount(value + 10 ** -digits));
}

function guidedFields(labels) {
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
            if (column[key] != null) field.setAttribute(key, column[key]);
        }
        if (column.type === "checkbox") field.checked = value === true;
        else field.value = value ?? "";
        return field;
    }
    function entries(choices, alphabetical) {
        const items = Object.entries(choices);
        if (alphabetical) {
            const locale = document.documentElement.lang.replace("_", "-") || undefined;
            const collator = new Intl.Collator(locale, {sensitivity: "base", numeric: true});
            items.sort((a, b) => collator.compare(optionText(a[1]), optionText(b[1])));
        }
        return items;
    }
    function select(choices, selected, alphabetical = false) {
        const field = element("select");
        field.append(new Option(labels.pick, ""));
        for (const [key, label] of entries(choices, alphabetical)) {
            field.append(new Option(optionText(label), key, false, key === String(selected)));
        }
        return field;
    }
    function kindTable(target, headings, widths) {
        const table = element("div", undefined, "cs-leave-table");
        const header = element("div", undefined, "cs-leave-header");
        const minimum = widths.reduce((total, width) => total + width, 0) + 8 * (widths.length - 1) + 22;
        table.style.setProperty("--cs-leave-grid", widths.map(width => `minmax(${width}px, ${width}fr)`).join(" "));
        const resize = () => table.classList.toggle("cs-leave-stacked", table.clientWidth < minimum ||
            (table.classList.contains("cs-time-table") && table.clientWidth <= 386));
        table.resizeObserver = new ResizeObserver(resize);
        table.resizeObserver.observe(table);
        for (const title of headings) header.append(element("strong", title));
        table.append(header);
        target.append(table);
        return table;
    }
    function picker(field) {
        const wrapper = element("span", undefined, "cs-leave-select");
        const chosen = element("span", undefined, "cs-leave-selected");
        chosen.setAttribute("aria-hidden", "true");
        const update = () => { chosen.textContent = field.selectedOptions[0]?.textContent || labels.pick; };
        update();
        field.addEventListener("input", update);
        field.addEventListener("change", update);
        wrapper.append(chosen, field);
        return wrapper;
    }
    function personInput(person, names, update) {
        const name = Object.hasOwn(names, person) ? names[person] : typeof person === "string" ? person : "";
        const field = input({type: "text"}, name);
        field.maxLength = 200;
        field.placeholder = labels.fullName;
        field.autocomplete = "off";
        field.addEventListener("input", () => update(field.value === name ? person : field.value.trim()));
        return field;
    }
    return {element, button, optionText, labelField, input, select, kindTable, picker, entries, personInput};
}

// Keep the complete form mounted while a draft saves or follow-up boxes appear.
export function setupControl(target, view, labels, markControl) {
    const {element, input, select, picker, labelField} = guidedFields(labels);
    const controls = [];
    const fields = new Map();
    target.classList.add("cs-time", "cs-company-form", "cs-setup-form");
    target.addEventListener("input", markControl);
    for (const step of view.steps) {
        const {id, question, control, choices} = step;
        const value = Object.hasOwn(view.value, id) ? view.value[id] : view.initial?.[id];
        const box = element("div", undefined, "cs-company-field cs-time-form");
        box.dataset.timeStep = id;
        target.append(box);
        if (["hiring_people", "joining_list", "person", "people"].includes(control)) {
            controls.push([step, timeControl(box, step, value, labels, markControl)]);
            continue;
        }
        let field;
        if (control === "one") {
            const selected = value === true ? "yes" : value === false ? "no" : value;
            field = select(choices, selected);
            if (view.setup_form === "payai_actions" && id === "look") {
                field.options[0].textContent = labels.keepValue;
            }
        } else if (control === "text" || control === "emails") {
            field = element("textarea");
            field.rows = 2;
            field.maxLength = control === "emails" ? 6000 : 500;
            field.value = typeof value === "string" ? value : "";
        } else {
            field = input({type: control, min: choices.min, max: choices.max, step: choices.whole ? 1 : null},
                value === false ? "" : value);
        }
        field.dataset.box = id;
        box.append(labelField(question, control === "one" ? picker(field) : field));
        fields.set(id, {box, field});
        controls.push([step, () => box.hidden ? "" : field.value]);
    }
    function followUp(key, answer, dependents) {
        const parent = fields.get(key).field;
        const update = () => {
            for (const id of dependents) fields.get(id).box.hidden = parent.value !== answer;
        };
        parent.addEventListener("input", update);
        update();
    }
    if (view.setup_form === "course_reminders") followUp("reminders", "yes", ["manager_days", "hr_days"]);
    if (view.setup_form === "policy_questions") followUp("on", "yes", ["person_day", "company_day"]);
    if (view.setup_form === "review_date") followUp("reveal", "date", ["reveal_date"]);
    if (view.setup_form === "review_scores") {
        const total = element("output", undefined, "cs-time-amount");
        const update = () => {
            const score = [...fields.values()].reduce((sum, {field}) =>
                sum + (field.type === "number" ? Number(field.value) : 0), 0);
            total.textContent = labels.scoreTotal + " · " + score;
        };
        target.append(total);
        target.addEventListener("input", update);
        update();
    }
    return controls;
}

// Render related answers together. All controls read their own current value,
// so a response to an earlier autosave cannot replace a newer selection.
export function companyControl(target, view, labels, markControl) {
    const {element, input, select, picker, labelField} = guidedFields(labels);
    const fields = new Map();
    const controls = [];
    target.classList.add("cs-company-form", "cs-time");
    const removable = new Set(view.company_form.removable || []);
    if (removable.size) target.append(element("p", labels.keepHelp, "cs-company-help"));
    if (view.company_form.line_help) target.append(element("p", view.company_form.line_help, "cs-company-help"));
    for (const step of view.steps) {
        const {id, choices, question} = step;
        if (id === "logo_use" && view.company_form.no_logo) {
            target.append(element("p", view.company_form.no_logo, "pbgs-hint"));
            const settings = view.company_form.logo_settings;
            if (settings) {
                const link = element("a", settings.label, "cs-link");
                link.href = settings.href;
                target.append(link);
            }
            controls.push([step, () => "none"]);
            continue;
        }
        const raw = view.value[id] ?? view.initial[id] ?? "";
        const removing = removable.has(id) && raw?.remove === true;
        const value = removing ? "" : raw;
        const multiline = id === "place" || id === "bring";
        const node = step.control === "one" ? select(choices, value, true) :
            multiline ? element("textarea") : input({type: "text"}, value);
        if (multiline) {
            node.rows = 3;
            node.value = value;
        }
        if (id === "email" || id === "phone" || id === "website") {
            node.inputMode = {email: "email", phone: "tel", website: "url"}[id];
        }
        node.dataset.box = id;
        fields.set(id, node);
        const label = labelField(question, step.control === "one" ? picker(node) : node);
        label.dataset.timeStep = id;
        if (id === "colour") {
            const swatch = element("span", undefined, "cs-brand-swatch");
            swatch.setAttribute("aria-hidden", "true");
            const paint = () => {
                swatch.style.backgroundColor = /^#[0-9a-f]{6}$/i.test(node.value.trim()) ? node.value.trim() : "";
            };
            paint();
            node.addEventListener("input", paint);
            const colour = element("span", undefined, "cs-brand-colour");
            node.replaceWith(colour);
            colour.append(node, swatch);
        }
        if (removable.has(id) && step.control !== "one") {
            const group = element("div", undefined, "cs-company-field");
            const remove = input({type: "checkbox"}, removing);
            remove.setAttribute("aria-label", question + " · " + labels.remove);
            const choice = element("label", undefined, "cs-time-check");
            choice.append(remove, labels.remove);
            node.placeholder = labels.keepValue;
            node.disabled = removing;
            remove.addEventListener("input", () => { node.disabled = remove.checked; });
            group.append(label, choice);
            target.append(group);
            controls.push([step, () => remove.checked ? {remove: true} : node.value]);
        } else {
            target.append(label);
            controls.push([step, () => {
                if (id === "state_id" && node.value === "remove") return {remove: true};
                return id === "state_id" || id === "country_id" ? Number(node.value) || false : node.value;
            }]);
        }
    }
    const country = fields.get("country_id");
    const province = fields.get("state_id");
    if (country && province) {
        function updateProvince(selected) {
            const options = view.company_form.regions[country.value] || {};
            const list = select(options, selected, true);
            const canRemove = removable.has("state_id");
            list.options[0].textContent = canRemove ? labels.keepValue : labels.noProvince;
            if (canRemove) list.append(new Option(labels.remove, "remove"));
            province.replaceChildren(...list.childNodes);
            province.value = canRemove && selected?.remove ? "remove" : Object.hasOwn(options, selected) ? selected : "";
            province.disabled = !canRemove && !Object.keys(options).length;
            province.parentElement.querySelector(".cs-leave-selected").textContent = province.selectedOptions[0].textContent;
            province.closest("label").hidden = province.disabled;
        }
        updateProvince(view.value.state_id);
        country.addEventListener("input", () => updateProvince(false));
    }
    target.addEventListener("input", markControl);
    return controls;
}

const timeTables = new Set(["claim_year_limits", "trip_cost_types", "job_levels", "cost_centres", "people_scope", "table", "overtime_rules", "work_weeks", "repeating_roster", "days_off",
    "shift_cover", "schedule_budget", "week_people", "late_groups", "tax_year_start", "normal_days", "pay_month_dates"]);

// Keep the positions of the original placeholders. A newly typed word
// such as "manager" is ordinary text, even if it matches a displayed name.
function showTaskTitle(field, row, template, terms, standard) {
    let spans = [];
    let shown = "";
    let offset = 0;
    for (const match of template.matchAll(/\{(?:manager|name)\}/g)) {
        const token = match[0];
        if (!terms[token]) continue;
        shown += template.slice(offset, match.index);
        spans.push({token, start: shown.length, end: shown.length + terms[token].length});
        shown += terms[token];
        offset = match.index + token.length;
    }
    shown += template.slice(offset);
    const original = row.title;
    const initial = shown;
    const placeholders = spans.map(span => ({...span}));
    field.value = shown;
    let selection;
    field.addEventListener("beforeinput", () => {
        selection = [field.selectionStart, field.selectionEnd];
    });
    field.addEventListener("input", () => {
        const text = field.value;
        if (standard && text === initial) {
            row.title = original;
            shown = text;
            spans = placeholders.map(span => ({...span}));
            selection = null;
            return;
        }
        let left = 0;
        let right = 0;
        const [start, end] = selection || [shown.length, 0];
        selection = null;
        while (left < start && text[left] === shown[left]) left++;
        while (right < shown.length - Math.max(left, end) && right < text.length - left &&
            text.at(-1 - right) === shown.at(-1 - right)) right++;
        const delta = text.length - shown.length;
        spans = spans.filter(span => {
            if (span.end <= left) return true;
            if (span.start < shown.length - right) return false;
            span.start += delta;
            span.end += delta;
            return true;
        });
        shown = text;
        row.title = spans.reduceRight((value, span) =>
            value.slice(0, span.start) + span.token + value.slice(span.end), text);
    });
}

// Use the same grid, native pickers and labels as leave and approvals. Keep
// incomplete edits local to this control until the existing draft reader runs.
export function timeControl(target, step, initial, labels, markControl) {
    const {element, input, select, labelField, button, kindTable, picker, entries, personInput} = guidedFields(labels);
    const columnsForRows = new WeakSet();
    const {control} = step;
    const c = {...step.choices};
    if (c.shift_times) {
        c.shifts = Object.fromEntries(Object.entries(c.shifts).map(([key, name]) =>
            [key, c.shift_times[key] ? name + " · " + c.shift_times[key] : name]));
    }
    const copy = value => JSON.parse(JSON.stringify(value));
    const grid = parent => {
        const box = element("div", undefined, "cs-time-grid");
        parent.append(box);
        return box;
    };
    function action(text, callback, remove = false) {
        const node = button(text, callback);
        const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
        const path = document.createElementNS(svg.namespaceURI, "path");
        // Lucide plus / minus.
        svg.setAttribute("viewBox", "0 0 24 24");
        svg.setAttribute("aria-hidden", "true");
        path.setAttribute("d", remove ? "M5 12h14" : "M5 12h14M12 5v14");
        svg.append(path);
        node.prepend(svg);
        return node;
    }
    function section(parent, text, folded = false) {
        const box = element(folded ? "details" : "section", undefined, "cs-time-section");
        box.append(element(folded ? "summary" : "h3", text));
        parent.append(box);
        return box;
    }
    function field(parent, obj, key, title, type, spec = {}) {
        const isPick = typeof type === "object";
        const node = isPick ? select(type, obj[key], spec.id || spec.sort) : input({type, ...spec}, obj[key]);
        if (isPick && spec.id && obj[key] && !Object.hasOwn(type, obj[key])) {
            // Preserve the stale selection until the client explicitly replaces it.
            const missing = new Option(labels.missingChoice, String(obj[key]), true, true);
            missing.disabled = true;
            node.append(missing);
            node.setAttribute("aria-invalid", "true");
            node.addEventListener("input", () => {
                missing.remove();
                node.removeAttribute("aria-invalid");
            }, {once: true});
        }
        if (isPick && spec.blank) node.options[0].textContent = spec.blank;
        node.dataset.box = key;
        const label = labelField("", isPick ? picker(node) : node);
        const column = spec.column || parent.classList.contains("cs-time-columns");
        label.prepend(element("span", title, column ? "cs-leave-cell-label" : ""));
        if (type === "checkbox") {
            label.className = "cs-time-check";
            label.prepend(node);
        }
        parent.append(label);
        node.addEventListener("input", () => {
            if (type === "checkbox") obj[key] = node.checked;
            else if (spec.id) obj[key] = node.value ? Number(node.value) : false;
            else if (type === "number" && node.value !== "") obj[key] = Number(node.value);
            else obj[key] = node.value;
        });
        return node;
    }
    function checklist(parent, row, key, options, title) {
        const list = element("fieldset", undefined, "cs-time-list");
        list.append(element("legend", title));
        parent.append(list);
        const available = entries(options, true);
        for (const id of row[key] || []) {
            if (!Object.hasOwn(options, id)) available.push([id, labels.removeMissing]);
        }
        for (const [id, name] of available) {
            const checked = (row[key] || []).map(Number).includes(Number(id));
            const node = field(list, {chosen: checked}, "chosen", name, "checkbox");
            node.dataset.box = key;
            node.addEventListener("input", () => {
                const ids = new Set((row[key] || []).map(Number));
                if (node.checked) ids.add(Number(id));
                else ids.delete(Number(id));
                row[key] = [...ids];
            });
        }
        return list;
    }
    // Rebuild just the changed list. The surrounding controls retain their state.
    function repeat(parent, rows, addText, blank, renderRow, {max = Infinity, min = 0, fixed = false, reorder = false} = {}) {
        const body = element("div", undefined, "cs-time-rows");
        const add = action(addText, () => {
            rows.push(blank());
            draw();
            markControl();
            body.lastElementChild.querySelector("input,select,textarea")?.focus();
        });
        function draw() {
            for (const table of body.querySelectorAll(".cs-leave-table")) table.resizeObserver?.disconnect();
            body.replaceChildren();
            rows.forEach((row, i) => {
                const card = element("div", undefined, "cs-leave-row");
                if (columnsForRows.has(parent)) card.dataset.timeRow = i;
                renderRow(card, row, i);
                if (reorder && rows.length > 1) {
                    const actions = element("div", undefined, "cs-controls");
                    for (const offset of [-1, 1]) {
                        const next = i + offset;
                        const move = button(offset < 0 ? labels.moveUp : labels.moveDown, () => {
                            rows.splice(next, 0, ...rows.splice(i, 1));
                            draw();
                            markControl();
                            body.children[next].querySelector("input").focus();
                        });
                        move.disabled = next < 0 || next >= rows.length;
                        actions.append(move);
                    }
                    card.append(actions);
                }
                if (!fixed && rows.length > min) {
                    const remove = action(labels.remove, () => {
                        rows.splice(i, 1);
                        draw();
                        markControl();
                        (body.children[i]?.querySelector("input,select,textarea") || add).focus();
                    }, true);
                    remove.classList.add("cs-time-remove");
                    remove.setAttribute("aria-label", labels.remove_row.replace("%s", i + 1));
                    card.append(remove);
                }
                body.append(card);
            });
            add.hidden = fixed || rows.length >= max;
        }
        parent.append(body, add);
        draw();
        return add;
    }
    function table(parent, titles, widths) {
        const node = kindTable(parent, titles, widths);
        node.classList.add("cs-time-table");
        return node;
    }
    target.classList.add("cs-time");
    if (control === "person" || control === "people") {
        const multiple = control === "people";
        const empty = multiple ? Array.isArray(initial) && !initial.length : initial === false;
        const values = multiple ? initial : [initial || ""];
        const rows = (Array.isArray(values) && values.length ? values : [""]).map(person => ({person}));
        const shared = field(target, {empty}, "empty", c.empty, "checkbox");
        const list = element("div", undefined, "cs-time-form");
        target.append(list);
        repeat(list, rows, labels.addMember, () => ({person: ""}), (card, row) => {
            card.append(labelField(step.question, personInput(row.person, c.names, value => row.person = value)));
        }, {min: 1, max: 100, fixed: !multiple});
        const toggle = () => { list.hidden = shared.checked; };
        shared.addEventListener("input", toggle);
        toggle();
        return () => multiple ? (shared.checked ? [] : rows.map(row => row.person))
            : (shared.checked ? false : rows[0].person ?? "");
    }
    if (control === "joining_list") {
        const blank = () => ({id: false, kind: "", title: "", owner: "", days: 0});
        const rows = initial?.length ? copy(initial) : [blank()];
        target.append(element("p", labels.taskHelp, "cs-company-help"));
        repeat(target, rows, labels.add, blank, (card, row) => {
            // Keep the saved task template intact when editing dates or
            // moving rows. Only expand placeholders that this task uses.
            const original = typeof row.title === "string" ? row.title : "";
            const standard = Object.hasOwn(c.taskTitles || {}, original);
            const template = standard ? c.taskTitles[original] : original;
            const terms = standard ? c.taskWords : c.originalWords || c.taskWords;
            const title = field(card, row, "title", labels.taskName, "text");
            title.maxLength = 200;
            if (standard || terms) showTaskTitle(title, row, template, terms || {}, standard);
            const cells = grid(card);
            field(cells, row, "kind", labels.taskType, c.kinds).disabled = Boolean(row.id);
            field(cells, row, "owner", labels.taskOwner, c.owners);
            field(cells, row, "days", labels.taskDays, "number", {min: c.min, max: c.max});
        }, {min: 1, max: 250, reorder: true});
        return () => copy(rows);
    }
    if (control === "hiring_people") {
        const blank = () => ({country: "", recruiter: "", lead: false, standin: false, start: "", end: ""});
        const rows = (initial?.length ? copy(initial) : [blank()]).map(row => {
            const clear = {};
            for (const key of ["lead", "standin", "start", "end"]) {
                clear[key] = row[key] === "remove";
                if (clear[key]) row[key] = "";
            }
            return {row, clear};
        });
        target.append(element("p", labels.keepHelp, "cs-company-help"));
        repeat(target, rows, c.add_country, () => ({row: blank(), clear: {}}), (card, {row, clear}) => {
            const country = select(c.countries, row.country, true);
            country.append(new Option(c.fallback, "all", false, row.country === false));
            const group = element("optgroup");
            group.label = c.add_country;
            for (const [key, title] of entries(c.available, true)) {
                group.append(new Option(title, key, false, String(row.country) === key));
            }
            country.append(group);
            country.addEventListener("input", () => {
                row.country = country.value === "all" ? false : country.value;
            });
            card.append(labelField(labels.country, picker(country)));
            for (const key of ["recruiter", "lead", "standin"]) {
                const pair = element("div", undefined, "cs-time-pair");
                const person = personInput(row[key], c.names, value => row[key] = value);
                pair.append(labelField(c[key], person));
                if (key !== "recruiter") {
                    const remove = field(pair, clear, key, c.remove + " · " + c[key], "checkbox");
                    const toggle = () => { person.disabled = remove.checked; };
                    remove.addEventListener("input", toggle);
                    toggle();
                }
                card.append(pair);
            }
            const dates = grid(card);
            const start = field(dates, row, "start", c.start, "date");
            const end = field(dates, row, "end", c.end, "date");
            const remove = field(card, clear, "start", labels.clearDates, "checkbox");
            const update = () => {
                remove.disabled = Boolean(clear.standin);
                remove.checked = Boolean(clear.standin || clear.start);
                start.disabled = end.disabled = remove.checked;
            };
            card.addEventListener("input", update);
            update();
        }, {min: 1, max: 250});
        return () => rows.map(({row, clear}) => {
            const result = {...row};
            if (clear.lead) result.lead = "remove";
            if (clear.standin) result.standin = "remove";
            if (clear.standin || clear.start) result.start = result.end = "remove";
            return result;
        });
    }
    if (control === "trip_cost_types") {
        const rows = (initial || []).map(({name}) => ({
            name: Object.hasOwn(c.names || {}, name) ? c.names[name] : name,
        }));
        const existing = section(target, c.current);
        const list = element("ul", undefined, "cs-time-amount");
        for (const name of c.items) list.append(element("li", name));
        existing.append(c.items.length ? list : element("p", c.empty));
        const hint = element("p", c.help, "pbgs-hint");
        if (c.url) {
            const link = element("a", c.path);
            link.href = c.url;
            link.addEventListener("click", () => {
                try {
                    window.localStorage.setItem("pbhub.expenses.lens.v1", "workspace_settings");
                    window.sessionStorage.setItem("pbst.ws.expenses.step", c.step);
                } catch {
                    // The path still describes how to find the card without browser storage.
                }
            });
            hint.append(" ", link);
        }
        existing.append(hint);
        columnsForRows.add(target);
        const add = repeat(target, rows, c.add, () => ({name: ""}),
            (card, row) => field(card, row, "name", c.title, "text"));
        add.className = "pbgs-btn pbgs-btn--sm cs-people-add";
        return () => copy(rows);
    }
    if (control === "claim_year_limits") {
        const blank = () => ({year: c.year, currency: c.currency});
        const rows = initial?.length ? copy(initial) : [blank()];
        if (c.limits.length) {
            const existing = section(target, c.current, c.limits.length > 4);
            const list = element("ul", undefined, "cs-time-amount");
            for (const item of c.limits) {
                const text = item.personal ? [c.kinds[item.kind], item.year, item.label]
                    : [c.kinds[item.kind], item.year, item.money, c.everyone, item.fixed ? c.fixed : ""];
                list.append(element("li", text.filter(value => value !== "").join(" · ")));
            }
            existing.append(list);
        }
        const headings = [...c.titles];
        headings[2] += " · " + c.currency;
        const list = table(target, headings, [170, 95, 145]);
        columnsForRows.add(list);
        list.classList.add("cs-people-table");
        const add = repeat(list, rows, c.add, () => ({...blank(), year: rows[0].year}),
            (card, row) => {
                if (Object.hasOwn(c.kinds, row.kind)) row.name = c.sources?.[row.kind] ?? c.kinds[row.kind];
                const kind = field(card, row, "kind", headings[0], c.kinds, {column: true, id: true});
                const year = field(card, row, "year", headings[1], "number",
                    {column: true, min: 2000, max: 2100, step: 1});
                const amount = field(card, row, "amount", headings[2], "text", {column: true});
                const hint = moneyHint(amount);
                function refresh() {
                    for (const option of kind.options) {
                        if (option.value in c.kinds) option.disabled = c.limits.some(item =>
                            item.fixed && !item.personal && item.year === row.year && item.kind === Number(option.value));
                    }
                    const blocked = kind.selectedOptions[0]?.disabled || row.currency !== c.currency;
                    amount.disabled = Boolean(blocked);
                    if (blocked) hint.textContent = c.fixed;
                    else {
                        const value = showMoney(amount, hint, {unit: c.currency, digits: c.digits, claim: true}, labels.money, row.amount);
                        if (value === 0 && c.zero && row.year) hint.textContent += " · " + c.zero.replace("%(year)s", row.year);
                    }
                }
                if (row.currency !== c.currency) {
                    // Never relabel or convert a draft when the company currency changed.
                    const reset = button(c.reenter, () => {
                        row.currency = c.currency;
                        amount.value = row.amount = "";
                        reset.remove();
                        refresh();
                        markControl();
                        amount.focus();
                    });
                    amount.value = "";
                    if (Number.isFinite(row.amount)) {
                        reset.textContent = row.currency + " " + new Intl.NumberFormat(
                            document.documentElement.lang.replace("_", "-") || undefined,
                            {maximumFractionDigits: 12}).format(row.amount) + " · " + c.reenter;
                    }
                    hint.after(reset);
                }
                kind.addEventListener("input", () => { row.name = c.sources?.[row.kind] ?? c.kinds[row.kind]; refresh(); });
                year.addEventListener("input", refresh);
                amount.addEventListener("input", refresh);
                refresh();
            }, {min: 1});
        add.className = "pbgs-btn pbgs-btn--sm cs-people-add";
        return () => copy(rows);
    }
    if (["job_levels", "cost_centres", "people_scope"].includes(control)) {
        const jobs = control === "job_levels";
        const centres = control === "cost_centres";
        const headings = jobs ? [labels.jobTitle, labels.level] : centres ?
            [labels.code, labels.name, labels.team] : [labels.scopeName, labels.figures, labels.limitTo];
        const rows = initial?.length ? copy(initial) : [{}];
        const list = table(target, headings, jobs ? [165, 145] : centres ? [96, 150, 150] : [160, 140, 140]);
        columnsForRows.add(list);
        list.classList.add("cs-people-table");
        function suggestions(key, options) {
            const choices = element("datalist");
            choices.id = "cs-" + control + "-" + key;
            for (const item of options) {
                const option = new Option(item.fixed ? labels.sharedLevel : "", item.name);
                choices.append(option);
            }
            target.append(choices);
            return choices.id;
        }
        const jobList = jobs && suggestions("job", (c.jobs || []).map(name => ({name})));
        const levels = jobs && suggestions("level", c.levels || []);
        const codes = centres && suggestions("code", Object.keys(c.centres || {}).map(name => ({name})));
        const addRow = repeat(list, rows, labels.add, () => ({}), (card, row) => {
            const cell = (key, title, type = "text", spec = {}) => field(card, row, key, title, type, {column: true, ...spec});
            if (jobs) {
                cell("job", labels.jobTitle).setAttribute("list", jobList);
                const level = cell("level", labels.level);
                level.setAttribute("list", levels);
                const fixed = element("small", labels.sharedLevel, "cs-time-amount");
                level.after(fixed);
                const showFixed = () => {
                    fixed.hidden = !(c.levels || []).some(item => item.fixed &&
                        item.name.toLocaleLowerCase() === level.value.trim().toLocaleLowerCase());
                };
                showFixed();
                level.addEventListener("input", showFixed);
            } else if (centres) {
                const code = cell("code", labels.code);
                code.setAttribute("list", codes);
                const name = cell("name", labels.name);
                cell("team", labels.team, c.teams || {}, {id: true});
                const match = () => Object.keys(c.centres || {}).find(key =>
                    key.toLocaleLowerCase() === code.value.trim().toLocaleLowerCase());
                let prior = match();
                code.addEventListener("input", () => {
                    const key = match();
                    if (!name.value || (prior && name.value === c.centres[prior])) {
                        name.value = row.name = key ? c.centres[key] : "";
                    }
                    prior = key;
                });
            } else {
                const person = cell("person", labels.scopeName);
                if (typeof row.person === "number") person.value = c.names?.[row.person] || "";
                const available = Object.fromEntries(Object.entries(c.kinds || {}).filter(([key]) =>
                    key === "all" || Object.keys(c[key] || {}).length));
                const kind = cell("kind", labels.figures, available);
                const destination = element("div", undefined, "cs-time-columns");
                card.append(destination);
                function limits() {
                    destination.replaceChildren();
                    if (row.kind === "all") {
                        row.ref = false;
                        destination.append(element("small", labels.keepLimit, "cs-time-amount"));
                        return;
                    }
                    const ref = field(destination, row, "ref", labels.limitTo, c[row.kind] || {}, {id: true});
                    ref.disabled = !row.kind;
                }
                kind.addEventListener("input", () => { row.ref = false; limits(); });
                limits();
            }
        }, {min: 1});
        addRow.className = "pbgs-btn pbgs-btn--sm cs-people-add";
        return () => copy(rows);
    }
    if (control === "tax_year_start" || control === "normal_days") {
        const tax = control === "tax_year_start";
        const headings = tax ? [labels.payScheme, labels.taxMonth] : [labels.payScheme, labels.dayBasis, labels.fixedDays];
        const list = table(target, headings, tax ? [200, 175] : [175, 165, 127]);
        const rows = [];
        for (const scheme of c.schemes) {
            const card = element("div", undefined, "cs-leave-row");
            card.dataset.timeRow = rows.length;
            const name = element("div", undefined, "cs-leave-name");
            name.append(element("strong", scheme.name),
                element("span", [scheme.country, scheme.currency, scheme.status].filter(Boolean).join(" · ")));
            card.append(name);
            list.append(card);
            const prior = initial?.find(item => Number(item.scheme_id) === scheme.id);
            const row = {scheme_id: scheme.id};
            rows.push(row);
            if (tax) {
                row.month = prior?.month ?? "";
                field(card, row, "month", labels.taxMonth, c.options, {column: true})
                    .setAttribute("aria-label", scheme.name + " · " + labels.taxMonth);
                continue;
            }
            row.standard_day_basis = prior?.standard_day_basis ?? "";
            const basis = field(card, row, "standard_day_basis", labels.dayBasis, c.options, {column: true});
            basis.setAttribute("aria-label", scheme.name + " · " + labels.dayBasis);
            const amount = field(card, row, "fixed_standard_days", labels.fixedDays, "number",
                {column: true, min: 0.0001, step: 0.0001});
            amount.setAttribute("aria-label", scheme.name + " · " + labels.fixedDays);
            amount.value = prior?.fixed_standard_days ?? "";
            const show = () => {
                amount.closest("label").hidden = basis.value !== "fixed";
                if (basis.value === "fixed") row.fixed_standard_days = amount.value === "" ? "" : Number(amount.value);
                else delete row.fixed_standard_days;
            };
            basis.addEventListener("input", show);
            show();
        }
        return () => copy(rows);
    }
    if (control === "pay_month_dates") {
        // A month may have closed since this draft was first edited.
        const rows = copy((initial || c.suggested || []).map(row => c.closed?.[row.month] || row));
        const language = document.documentElement.lang.replace("_", "-");
        const locale = !language || language.startsWith("en") ? "en-GB" : language;
        const months = new Intl.DateTimeFormat(locale, {month: "long", year: "numeric", timeZone: "UTC"});
        const dates = new Intl.DateTimeFormat(locale, {day: "numeric", month: "short", year: "numeric", timeZone: "UTC"});
        target.append(element("strong", c.scheme), element("p", labels.reminderHelp, "pbgs-hint"));
        const list = table(target, [labels.month, labels.closeDate, labels.payday, labels.reminders], [120, 155, 155, 120]);
        rows.forEach((row, index) => {
            const card = element("div", undefined, "cs-leave-row");
            card.dataset.timeRow = index;
            list.append(card);
            const start = new Date(row.month);
            const month = Number.isNaN(start.valueOf()) ? labels.missingChoice : months.format(start);
            const name = element("div", undefined, "cs-leave-name");
            name.append(element("strong", month));
            card.append(name);
            const closed = c.closed?.[row.month];
            if (closed) name.append(element("span", labels.closed, "pbgs-chip"));
            for (const [key, title] of [["cutoff_date", labels.closeDate], ["pay_date", labels.payday],
                ["reminder_offset_days", labels.reminders]]) {
                const isDate = key !== "reminder_offset_days";
                if (closed) {
                    const cell = element("div", undefined, "cs-leave-cell");
                    cell.append(element("span", title, "cs-leave-cell-label"),
                        element("span", isDate ? dates.format(new Date(row[key])) : row[key].split(",").join(", ")));
                    card.append(cell);
                    continue;
                }
                const node = field(card, row, key, title, isDate ? "date" : "text", {column: true});
                node.setAttribute("aria-label", month + " · " + title);
                if (isDate) {
                    const display = element("small", "", "cs-time-amount");
                    node.after(display);
                    const show = () => { display.textContent = node.value ? dates.format(node.valueAsDate) : ""; };
                    node.addEventListener("input", show);
                    show();
                }
            }
        });
        return () => copy(rows);
    }
    if (control === "table") {
        const rows = [];
        const keys = Object.keys(c.columns);
        const list = table(target, [labels.shift, ...Object.values(c.columns)], [135, ...keys.map(() => 118)]);
        for (const shift of c.rows) {
            const card = element("div", undefined, "cs-leave-row");
            const name = element("div", undefined, "cs-leave-name");
            name.append(element("strong", shift.name), element("span", shift.start + " – " + shift.end),
                element("span", labels.breakTotal + " · " + shift.minutes));
            card.append(name);
            list.append(card);
            if (shift.fixed) {
                card.append(element("p", shift.fixed, "cs-leave-reason"));
                continue;
            }
            const row = {shift_id: shift.shift_id, overtime_from: shift.end, break_minutes: shift.minutes,
                second_break_minutes: 0, ...initial?.find(r => Number(r.shift_id) === shift.shift_id)};
            card.dataset.timeRow = rows.length;
            rows.push(row);
            for (const key of keys) {
                const minutes = key.endsWith("minutes");
                const cell = field(card, row, key, c.columns[key], minutes ? "number" : "time",
                    minutes ? {column: true, min: 0, max: shift.minutes} : {column: true});
                cell.setAttribute("aria-label", shift.name + " · " + c.columns[key]);
            }
        }
        return () => copy(rows);
    }
    if (control === "overtime_rules") {
        if (!c?.sections?.length) {
            target.append(element("p", labels.rulesUnavailable, "pbgs-hint pbgs-hint--warn"));
            return () => undefined;
        }
        const page = copy(initial || {});
        const titles = Object.fromEntries(c.sections.map(s => [s.key, s.label]));
        const shifts = Object.fromEntries(c.shifts.map(s => [s.id, s.time ? s.name + " · " + s.time : s.name]));
        const l = c.labels;
        const blankGroup = () => ({name: "", basis: "shift", threshold: 8, method: "exact", minimum: 0,
            minimum_mode: "all", grace: 0, block: 30, required_normal: 0, allow_late: true, bands: []});
        page.date_from ??= c.suggested_date;
        page.groups ??= [blankGroup()];
        page.overtime_breaks ??= [];
        function number(parent, obj, key, column = false) {
            const [min, max] = c.limits[key];
            return field(parent, obj, key, l[key], "number",
                {min, max, step: ["threshold", "required_normal"].includes(key) ? "any" : 1, column});
        }
        field(grid(target), page, "date_from", l.date_from, "date", {min: c.date_limits[0], max: c.date_limits[1]});
        const groups = table(section(target, titles.groups), [l.name, l.basis, l.minimum, l.method], [140, 150, 112, 155]);
        repeat(groups, page.groups, labels.addGroup, blankGroup, (card, group, index) => {
            card.dataset.timeGroup = index;
            const col = {column: true};
            const name = field(card, group, "name", l.name, "text", col);
            name.maxLength = 150;
            if (group.key === "standard" && group.name === "Standard" && c.standard_label) {
                // Localize only the built-in display name. Saving an untouched
                // form must not rename the group for everyone else.
                name.value = c.standard_label;
            }
            const basis = field(card, group, "basis", l.basis, c.options.basis, col);
            const minimum = number(card, group, "minimum", true);
            const method = field(card, group, "method", l.method, c.options.method, col);
            const bandsHint = element("p", c.bands_later || "", "pbgs-hint");
            card.append(bandsHint);
            const extra = grid(card);
            const threshold = number(extra, group, "threshold");
            const block = number(extra, group, "block");
            const mode = field(extra, group, "minimum_mode", l.minimum_mode, c.options.minimum_mode);
            const more = grid(section(card, labels.moreRules, true));
            number(more, group, "required_normal");
            field(more, group, "allow_late", l.allow_late, "checkbox");
            const grace = number(more, group, "grace");
            const finish = section(card, titles.bands);
            group.bands ??= [];
            if (group.band_templates?.length) checklist(finish, group, "band_templates", shifts, l.shift_id);
            repeat(finish, group.bands, labels.addBand, () => ({}), (row, band, index) => {
                row.dataset.timeBand = index;
                const cells = grid(row);
                const shift = field(cells, band, "shift_id", l.shift_id, shifts, {id: true});
                const hint = element("p");
                shift.closest("label").append(hint);
                function displayFinish() {
                    const minutes = c.shifts.find(s => s.id === Number(shift.value))?.normal_end;
                    const pad = n => String(n).padStart(2, "0");
                    hint.textContent = minutes == null ? "" : labels.finish + " · " +
                        pad(Math.floor(minutes / 60) % 24) + ":" + pad(minutes % 60) +
                        (minutes >= 1440 ? " · " + c.next_day : "");
                }
                shift.addEventListener("input", displayFinish);
                displayFinish();
                for (const [key, title] of Object.entries(c.times)) {
                    const pair = element("div", undefined, "cs-time-pair");
                    cells.append(pair);
                    field(pair, band, key, title, "time");
                    const day = key + "_day";
                    if (band.next_day) band[day] ??= 1;
                    const dayLabel = labels.dayForTime?.replace("%s", () => title) || title;
                    const dayPick = field(pair, band, day, dayLabel, {0: labels.sameDay, 1: c.next_day,
                        2: labels.laterDays.replace("%s", 2), 3: labels.laterDays.replace("%s", 3)},
                        {blank: labels.autoDay, column: true});
                    dayPick.setAttribute("aria-label", dayLabel);
                    dayPick.addEventListener("input", () => {
                        if (dayPick.value === "") delete band[day];
                        else band[day] = Number(dayPick.value);
                    });
                }
                delete band.next_day;
            });
            function update() {
                const byShift = basis.value === "shift";
                method.querySelector('[value="bands"]').disabled = !byShift;
                bandsHint.hidden = byShift || !c.bands_later;
                if (!byShift && method.value === "bands") {
                    method.value = group.method = "exact";
                    method.dispatchEvent(new Event("change"));
                }
                threshold.closest("label").hidden = byShift;
                block.closest("label").hidden = method.value !== "blocks";
                mode.closest("label").hidden = !(Number(minimum.value) > 0);
                extra.hidden = byShift && method.value !== "blocks" && !(Number(minimum.value) > 0);
                grace.closest("label").hidden = method.value === "exact";
                finish.hidden = method.value !== "bands" || !byShift;
            }
            for (const node of [basis, minimum, method]) node.addEventListener("input", update);
            update();
        }, {max: c.maximum_groups, min: 1});
        const breaks = section(target, titles.overtime_breaks, true);
        repeat(breaks, page.overtime_breaks, labels.addBreak, () => ({}), (card, row, index) => {
            card.dataset.timePause = index;
            const cells = grid(card);
            field(cells, row, "start", l.start, "time");
            number(cells, row, "minutes");
        }, {max: c.maximum_breaks});
        const other = section(target, titles.other, true);
        const choices = grid(other);
        const shift = field(choices, page, "shift_choice", l.shift_choice, c.options.shift_choice);
        field(choices, page, "absence", l.absence, c.options.absence);
        if (c.auto_later) {
            shift.querySelector('[value="auto"]').disabled = true;
            other.append(element("p", c.auto_later));
        }
        const auto = element("div");
        other.append(auto);
        checklist(auto, page, "match_templates", Object.fromEntries(c.shifts.filter(s => s.has_rules)
            .map(s => [s.id, shifts[s.id]])), l.match_templates);
        const match = grid(auto);
        number(match, page, "match_minutes");
        number(match, page, "tie_minutes");
        const showMatch = () => { auto.hidden = shift.value !== "auto"; };
        shift.addEventListener("input", showMatch);
        showMatch();
        if (c.allowance_later) other.append(element("p", c.allowance_later));
        else {
            const allowance = grid(other);
            for (const key of ["allowance_late", "allowance_absence"]) field(allowance, page, key, l[key], c.options[key]);
            number(allowance, page, "allowance_days");
        }
        field(other, page, "holiday_base_when_worked", l.holiday_base_when_worked, "checkbox");
        return () => {
            const value = copy(page);
            // An omitted inactive setting inherits its current value on the server.
            // Keep empty visible boxes intact so the usual validation still applies.
            if (value.shift_choice !== "auto") {
                for (const key of ["match_minutes", "tie_minutes"]) {
                    if (value[key] === "") delete value[key];
                }
            }
            for (const group of value.groups) {
                if (group.basis === "shift" && group.threshold === "") delete group.threshold;
                if (group.method !== "blocks" && group.block === "") delete group.block;
                if (group.method === "exact" && group.grace === "") delete group.grace;
                if (group.method !== "bands") {
                    group.bands = [];
                    if (group.band_templates) group.band_templates = [];
                }
            }
            return value;
        };
    }
    const blank = () => {
        if (control === "work_weeks") return {weeks: [Array(7).fill(false)]};
        if (control === "repeating_roster") return {days: [false], teams: [{offset: 0}], work_on_holidays: false};
        if (control === "week_people") return {start_week: 1, mode: "replace"};
        return {};
    };
    const rows = initial?.length ? copy(initial) : [blank()];
    const department = (parent, row) => field(parent, row, "department_id", labels.department,
        c.departments, {id: true, blank: labels.allDepartments});
    function people(card, row) {
        const cells = grid(card);
        cells.classList.add("cs-time-columns");
        const audience = field(cells, row, "audience", labels.who, c.audience);
        if (control === "late_groups") field(cells, row, "group", labels.lateGroup, c.groups);
        else {
            const weeks = Object.fromEntries(Object.entries(c.weeks).map(([id, week]) => [id, week.name]));
            const week = field(cells, row, "week_id", labels.week, weeks, {id: true});
            field(cells, row, "date_from", labels.start, "date");
            const start = field(cells, row, "start_week", labels.startsOn, "number", {min: 1});
            function bound() {
                start.max = c.weeks[week.value]?.count || 1;
                start.readOnly = start.max === "1";
            }
            week.addEventListener("input", () => { row.start_week = 1; start.value = 1; bound(); });
            bound();
            field(cells, row, "mode", labels.mode, c.modes);
        }
        const departments = checklist(card, row, "departments", c.departments, c.audience.departments);
        const names = element("textarea");
        names.dataset.box = "people";
        names.rows = 3;
        names.value = (row.people || []).join("\n");
        names.addEventListener("input", () => {
            row.people = names.value.split(/\r?\n/).map(name => name.trim()).filter(Boolean);
        });
        const list = labelField(labels.names, names);
        list.className = "cs-leave-reason";
        card.append(list);
        function show() {
            departments.hidden = audience.value !== "departments";
            list.hidden = audience.value !== "names";
        }
        audience.addEventListener("input", show);
        show();
    }
    function pattern(card, row) {
        const existing = (c.rows || []).find(r => r.name === row.name);
        const form = element("div", undefined, "cs-time-form");
        if (c.rows?.length) {
            const pick = field(card, {selection: existing?.name}, "selection", labels.savedPattern,
                Object.fromEntries(c.rows.map(r => [r.name, r.name])), {blank: labels.newPattern, sort: true});
            pick.addEventListener("input", () => {
                const replacement = c.rows.find(r => r.name === pick.value);
                for (const key of Object.keys(row)) delete row[key];
                Object.assign(row, replacement ? copy(replacement) : blank());
                renderPattern(!!replacement);
            });
        }
        card.append(form);
        function renderPattern(saved) {
            form.replaceChildren();
            const cells = grid(form);
            field(cells, row, "name", labels.name, "text").readOnly = saved;
            if (control === "work_weeks") {
                const weekdays = new Intl.DateTimeFormat(document.documentElement.lang.replace("_", "-") || undefined, {weekday: "long"});
                repeat(form, row.weeks, labels.addWeek, () => Array(7).fill(false), (line, week, i) => {
                    line.append(element("strong", labels.weekNumber.replace("%s", i + 1)));
                    const days = grid(line);
                    for (let d = 0; d < 7; d++) {
                        field(days, week, d, weekdays.format(new Date(2024, 0, d + 1)), c.shifts,
                            {id: true, blank: labels.dayOff});
                    }
                }, {min: 1, max: c.maximum});
                return;
            }
            field(cells, row, "start_date", labels.first, "date");
            department(cells, row);
            field(cells, row, "work_on_holidays", labels.holidays, "checkbox");
            const days = element("div", undefined, "cs-time-days");
            days.dataset.box = "days";
            form.append(days);
            repeat(days, row.days, labels.addDay, () => false, (line, day, i) => {
                field(line, row.days, i, labels.dayNumber.replace("%s", i + 1), c.shifts, {id: true, blank: labels.dayOff});
            }, {min: 1, max: c.maximum});
            repeat(form, row.teams, labels.addTeam, () => ({offset: 0}), (line, team) => {
                const boxes = grid(line);
                field(boxes, team, "name", labels.team, "text").readOnly = saved;
                const start = field(boxes, {day: team.offset === "" ? "" : Number(team.offset) + 1},
                    "day", labels.teamDay, "number", {min: 1, max: c.maximum});
                start.addEventListener("input", () => { team.offset = start.value === "" ? "" : Number(start.value) - 1; });
            }, {min: 1, max: c.maximum_teams, fixed: saved});
        }
        renderPattern(!!existing);
    }
    if (c.current_lines?.length) {
        const current = section(target, labels.currentSettings, true);
        for (const [name, value] of c.current_lines) current.append(element("p", name + " · " + value));
    }
    if (c.country) target.append(element("strong", c.country));
    if (c.range_help) target.append(element("p", c.range_help, "pbgs-hint"));
    const budget = c.currency ? labels.budget + " · " + c.currency : labels.budget;
    const columns = {
        days_off: [labels.name, labels.kind, labels.first, labels.last],
        schedule_budget: [labels.department, labels.weekStart, budget],
        shift_cover: [labels.department, labels.shift, labels.when, labels.weekday + " / " + labels.date, labels.headcount],
        week_people: [labels.who, labels.week, labels.start, labels.startsOn, labels.mode],
        late_groups: [labels.who, labels.lateGroup],
    }[control];
    const list = columns ? table(target, columns, columns.map(() => 148)) : target;
    columnsForRows.add(list);
    repeat(list, rows, labels.add, blank, (card, row) => {
        if (c.audience) return people(card, row);
        if (control === "work_weeks" || control === "repeating_roster") return pattern(card, row);
        const cells = grid(card);
        cells.classList.add("cs-time-columns");
        if (control === "days_off") {
            field(cells, row, "name", labels.name, "text");
            field(cells, row, "kind", labels.kind, c.kinds);
            const first = field(cells, row, "date", labels.first, "date", {min: "2000-01-01", max: "2200-12-31"});
            const last = field(cells, row, "date_to", labels.last, "date");
            function limitRange() {
                last.min = first.value || "2000-01-01";
                const end = first.valueAsNumber + 30 * 86400000;
                last.max = Number.isFinite(end) && end < Date.UTC(2200, 11, 31)
                    ? new Date(end).toISOString().slice(0, 10) : "2200-12-31";
            }
            first.addEventListener("input", limitRange);
            limitRange();
        } else if (control === "schedule_budget") {
            department(cells, row);
            field(cells, row, "week_start", labels.weekStart, "date");
            const amount = field(cells, row, "amount", budget, "text");
            const hint = moneyHint(amount);
            const show = () => showMoney(amount, hint, {unit: c.currency, digits: c.decimals, stored_digits: c.stored_digits}, labels.money, row.amount);
            amount.addEventListener("input", show);
            show();
        } else {
            department(cells, row);
            field(cells, row, "template_id", labels.shift, c.shifts, {id: true, blank: labels.anyShift});
            // A blank date with the weekday cleared is still a pending Date choice.
            const byDate = row.date || (row.date === "" && row.weekday === false);
            const mode = field(cells, {when: byDate ? "date" : "weekday"}, "when", labels.when,
                {weekday: labels.weekday, date: labels.date});
            mode.options[0].disabled = true;
            const weekday = field(cells, row, "weekday", labels.weekday, c.weekdays);
            const date = field(cells, row, "date", labels.date, "date");
            function showDay() {
                date.closest("label").hidden = mode.value !== "date";
                weekday.closest("label").hidden = mode.value !== "weekday";
            }
            function chooseDay() {
                showDay();
                row.date = mode.value === "date" && date.value;
                row.weekday = mode.value === "weekday" && weekday.value;
            }
            mode.addEventListener("input", chooseDay);
            showDay();
            field(cells, row, "required_headcount", labels.headcount, "number", {min: 0});
        }
    }, {min: 1});
    return () => copy(rows).map(row => {
        if (!c.audience) return row;
        const {audience, group, week_id, date_from, start_week, mode} = row;
        const setting = control === "late_groups" ? {group} : {week_id, date_from, start_week, mode};
        return {audience, ...setting, departments: audience === "departments" ? row.departments || [] : [],
            people: audience === "names" ? row.people || [] : []};
    });
}

// Keep one warning as rows are added, removed, or replaced by a review.
export function watchSecretHint(stage, hint) {
    function place() {
        // Only written answers and the long text cells in ordinary answer rows.
        const field = [...stage.querySelectorAll('textarea, .cs-answer-row input[type="text"][data-key]')]
            .find(node => !node.readOnly && !node.matches(':disabled, [inputmode="decimal"]') &&
                !node.closest("[hidden]") && node.getClientRects().length);
        if (!field) {
            if (!hint.hidden) hint.hidden = true;
            return;
        }
        const anchor = field.closest(".cs-suppliers") || field;
        if (hint.nextElementSibling !== anchor) anchor.before(hint);
        if (hint.hidden) hint.hidden = false;
    }
    const observer = new MutationObserver(place);
    observer.observe(stage, {subtree: true, childList: true, attributes: true,
        attributeFilter: ["open", "hidden", "readonly", "disabled", "type"]});
    place();
    return observer;
}

/** Each question opens as a new page. Put the question list back where the reader left it. */
export function keepListPlace(list, key, store) {
    const groups = Array.from(list.querySelectorAll("details"));
    let saved;
    try {
        store ??= window.sessionStorage;
        saved = JSON.parse(store.getItem(key));
    } catch { /* Start from the current question. */ }
    if (saved && Array.isArray(saved.open)) {
        // Older sessions saved only the indexes of the top-level topics.
        const topics = list.querySelectorAll(":scope > details");
        for (const index of saved.open) {
            if (Number.isInteger(index) && topics[index]) topics[index].open = true;
        }
        for (const group of groups) {
            if (saved.open.includes(group.dataset.listKey)) group.open = true;
        }
        list.scrollTop = Number(saved.top) || 0;
        list.scrollLeft = Number(saved.left) || 0;
    }
    const current = list.querySelector('[aria-current="step"]');
    if (current && list.getClientRects().length) {
        const box = list.getBoundingClientRect();
        const item = current.getBoundingClientRect();
        // Move the list only, never the page, and only when the current question is out of sight.
        if (item.top < box.top || item.bottom > box.bottom) {
            const centre = item.top - box.top - (box.height - item.height) / 2;
            // With a place to keep, a question that is only just out of sight (its row grew, or
            // a line above it appeared) is shown by the smallest move. Centre it otherwise.
            const edge = item.top < box.top ? item.top - box.top - 8 : item.bottom - box.bottom + 8;
            const kept = saved && Array.isArray(saved.open) && Math.abs(edge) < box.height / 2;
            list.scrollTop += kept ? edge : centre;
        }
    }
    const remember = () => {
        try {
            store?.setItem(key, JSON.stringify({top: list.scrollTop, left: list.scrollLeft,
                open: groups.filter(group => group.open).map(group => group.dataset.listKey)}));
        } catch { /* Optional on this device. */ }
    };
    list.addEventListener("scroll", remember, {passive: true});
    for (const group of groups) group.addEventListener("toggle", remember);
    return remember;
}

function removeUsualOffer(page, id, move = true) {
    const item = page.querySelector(`[data-usual-topic] [data-usual-id="${id}"]`);
    if (item) {
        const dialog = item.closest("[data-usual-topic]");
        item.remove();
        const count = dialog.querySelectorAll("[data-usual-id]").length;
        const buttons = page.querySelectorAll(`[data-usual-all="${dialog.dataset.usualTopic}"]`);
        for (const control of [...buttons, dialog.querySelector("[data-usual-confirm]")]) {
            control.hidden = count < 2;
            control.textContent = control.textContent.replace(/\d+/, count);
        }
    }
    if (!move) return;
    for (const row of page.querySelectorAll(`[data-offered="${id}"]`)) {
        const group = row.parentElement;
        const heading = group.querySelector('[data-band-key="usual"]');
        let own = group.querySelector('[data-band-key="own"]');
        if (!own) {
            own = document.createElement(heading.tagName);
            own.className = "cs-band-heading";
            own.textContent = heading.dataset.ownTitle;
            own.dataset.bandKey = "own";
            Array.from(group.querySelectorAll("[data-offered]")).at(-1).after(own);
        }
        delete row.dataset.offered;
        row.querySelector("[data-usual-individual]")?.remove();
        own.after(row);
        if (!group.querySelector("[data-offered]")) heading.remove();
    }
}

function clearUsualResult(page) {
    const report = page.querySelector("[data-usual-result]:not([data-apply-result])");
    if (report) { report.hidden = true; report.textContent = ""; }
}

export function updateAnswerStatus(page, question, result, action) {
    if (result.usual_kept === false || action === "routes_draft") clearUsualResult(page);
    const restore = page.querySelector("[data-usual-restore]");
    if (restore && "restore_usual" in result) {
        if (!restore.hidden) removeUsualOffer(page, question);
        restore.hidden = !result.restore_usual;
        restore.dataset.token = result.restore_usual || "";
    }
    if (result.usual_kept === false) page.querySelector("main > [data-usual-kept]")?.remove();
    if (action === "start_empty" || (result.start_warning === false && page.querySelector("[data-start-warning]"))) {
        page.querySelector("[data-start-source]")?.remove();
    }
    if (result.start_unchecked === false) {
        for (const control of page.querySelectorAll(
            '[data-start-pending], [data-start-check], [data-start-guided], [data-action="start_empty"]'
        )) control.remove();
        const checked = page.querySelector("[data-start-checked]");
        if (checked) checked.hidden = false;
    }
    for (const status of page.querySelectorAll(`[data-status-id="${question}"]`)) {
        if (!result.status) continue;
        status.textContent = result.status;
        status.dataset.state = result.state || "answered";
        const {topicId, checkedCount, openCount} = status.dataset;
        if (!checkedCount || result.start_unchecked !== false) continue;
        const count = result.state === "answered" ? checkedCount : openCount;
        if (count) {
            for (const label of page.querySelectorAll(`[data-topic-count="${topicId}"]`)) label.textContent = count;
        }
    }
}

function mountAnswers() {
    "use strict";
    const page = document.querySelector(".cs-answers");
    if (!page || !page.dataset.question) return;
    const lifecycle = new AbortController();
    const {signal} = lifecycle;
    let remember, hints, header;
    const questions = page.querySelector("#cs-questions");
    if (questions) {
        remember = keepListPlace(questions,
            ["payobook-setup-list", page.dataset.reader, page.dataset.plan].join(":"));
        window.addEventListener("pagehide", remember, {signal});
    }
    const find = selector => page.querySelector(selector);
    const all = selector => Array.from(page.querySelectorAll(selector));
    page.addEventListener("input", event => {
        if (event.target.closest(".cs-answer-editor, .cs-pack")) clearUsualResult(page);
    }, {signal});
    const hint = find("main .cs-secret-hint");
    if (hint) hints = watchSecretHint(find("main"), hint);
    const topBar = find(".pbgs-top");
    if (topBar) {
        const updateHeaderOffset = () => {
            const bounds = topBar.getBoundingClientRect();
            const visible = getComputedStyle(topBar).position === "sticky"
                ? Math.max(0, Math.min(bounds.height, bounds.bottom)) : 0;
            page.style.setProperty("--cs-answer-top", visible + "px");
        };
        updateHeaderOffset();
        header = new ResizeObserver(updateHeaderOffset);
        header.observe(topBar);
        window.addEventListener("resize", updateHeaderOffset, {signal});
        window.addEventListener("scroll", updateHeaderOffset, {passive: true, capture: true, signal});
    }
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
            find("#cs-guide")?.scrollIntoView({block: "center"})), {once: true, signal});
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
    function revealMessage(message) {
        message.tabIndex = -1;
        message.setAttribute("aria-live", "assertive");
        requestAnimationFrame(() => {
            if (!message.isConnected || message.hidden) return;
            message.focus({preventScroll: true});
            message.scrollIntoView({block: "center"});
        });
    }
    function notice(message, callback) {
        const box = find("[data-error]");
        find("[data-error-message]").textContent = message || "";
        box.hidden = !message;
        if (message) revealMessage(box);
        const button = find("[data-retry]");
        if (button) button.hidden = !callback;
        retry = callback;
    }
    function saving(active, success = true) {
        find("[data-saved]").hidden = active || !success;
        find("[data-saving]").hidden = !active || !success;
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
    function showBoxError({box, error}) {
        let card;
        if (!box.time) {
            card = find(box.route ? `[data-route-id="${box.route}"]` : `[data-people-row="${box.row}"]`);
        } else if (box.field === "clarification") {
            card = find("[data-assist]");
        } else if (box.group != null) {
            card = find(`[data-time-group="${box.group}"]`);
            if (box.band != null) card = card?.querySelector(`[data-time-band="${box.band}"]`);
        } else if (box.pause != null) {
            card = find(`[data-time-pause="${box.pause}"]`);
        } else if (box.row != null) {
            card = find(`[data-time-row="${box.row}"]`) || all("[data-rows] .cs-answer-row")[box.row];
        } else {
            card = find(`[data-time-step="${box.field}"]`) || find('[data-time-step="rules"]');
            if (!card && all("[data-time-step]").length === 1) card = find("[data-time-step]");
        }
        const target = box.time ? card?.querySelector(`[data-box="${box.field}"], [data-key="${box.field}"]`) || card?.querySelector('[aria-invalid="true"]:not([aria-errormessage])') ||
            card?.querySelector("input:invalid,select:invalid,textarea:invalid,input,select,textarea") ||
            card?.querySelector(".cs-leave-name") :
            card?.querySelector(`[data-approval-field="${box.field}"]`);
        if (!target) return false;
        notice("");
        card.dispatchEvent(new Event("reveal"));
        for (let details = target.closest("details"); details; details = details.parentElement.closest("details")) details.open = true;
        const field = box.time ? target : target.querySelector('input[type="text"]') || target.querySelector("summary,select,textarea,input") || target;
        const message = document.createElement("p");
        message.setAttribute("role", "alert");
        message.className = "cs-route-error cs-box-error";
        message.textContent = error;
        find(".cs-box-error")?.remove();
        for (const previous of all('[aria-errormessage="cs-box-error"]')) {
            previous.removeAttribute("aria-invalid");
            previous.removeAttribute("aria-errormessage");
        }
        message.id = "cs-box-error";
        field.setAttribute("aria-errormessage", message.id);
        field.setAttribute("aria-invalid", "true");
        if (box.time && card.closest(".cs-leave-table")) card.prepend(message);
        else field.closest("label,details")?.after(message);
        if (!message.isConnected) target.after(message);
        card.addEventListener("input", () => {
            message.remove();
            field.removeAttribute("aria-invalid");
            field.removeAttribute("aria-errormessage");
        }, {once: true});
        if (box.time) {
            revealMessage(message);
            return true;
        }
        requestAnimationFrame(() => {
            field.focus({preventScroll: true});
            message.scrollIntoView({block: "center"});
        });
        return true;
    }
    async function request(path, data, onRetry) {
        data.set("csrf_token", csrf);
        data.set("question", question);
        data.set("revision", revision);
        const controller = new AbortController();
        const timeout = setTimeout(() => controller.abort(), /^(pack_read|routes_)/.test(data.get("action")) ? 90000 : 25000);
        try {
            const response = await fetch(path, { method: "POST", body: data, credentials: "same-origin", signal: controller.signal });
            const result = await response.json();
            if (result.box && showBoxError(result)) return false;
            if (!response.ok || result.error) {
                notice(result.error || networkMessage, response.status >= 500 ? onRetry : undefined);
                return false;
            }
            if (revision !== result.revision) {
                find("[data-ai-drafts]")?.replaceChildren();
                find("[data-ai-keep]")?.remove();
            }
            if (result.state === "answered") find("[data-ai-pending]")?.remove();
            revision = result.revision;
            const application = find("[data-client-application]");
            if (application && typeof result.application === "string") {
                // This is the same escaped server template as the initial page.
                const fragment = new DOMParser().parseFromString(result.application, "text/html");
                application.replaceChildren(...fragment.body.childNodes);
                const report = find("[data-usual-result]");
                if (report?.hasAttribute("data-apply-result")) report.hidden = true;
            }
            updateAnswerStatus(page, question, result, data.get("action"));
            if (data.get("action") === "start_empty" && !result.pack_view) {
                const rows = find("[data-rows]");
                if (rows) rows.replaceChildren(find("#cs-new-row").content.cloneNode(true));
            }
            if (result.gap && find("[data-gap]")) {
                find("[data-gap]").hidden = !result.gap.text;
                find("[data-gap-text]").textContent = result.gap.text || "";
                Object.assign(find("[data-focus-gap]").dataset, result.gap);
            }
            notice("");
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
    function save(action = "save", force = false) {
        if (packEditor && action === "save") return packEditor.flush();
        clearTimeout(timer);
        const snapshot = action === "clarify" ? {words: find("[data-clarification]").value} : editor ? value() : {};
        const version = changed;
        pending = pending.then(async () => {
            if (!force && !dirty && action === "save") return true;
            saving(true);
            const data = new FormData();
            data.set("action", action);
            data.set("value", JSON.stringify(snapshot));
            data.set("column_signature", page.dataset.columnSignature || "");
            const result = await request("/client-setup/answers/save", data, () => save(action, force));
            if (result && changed === version) dirty = false;
            saving(changed !== version, !!result);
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
        // Keep the guided editor's validation, draft queue and submit action.
        find("[data-start-guided]")?.addEventListener("click", () => submit.click());
        const none = find("[data-pack-none]");
        const change = find("[data-pack-change]");
        const keep = find("[data-pack-keep]");
        let view = JSON.parse(root.dataset.packView);
        let active = view.step;
        let askingPerson = false;
        let requestWords = "";
        let editing = false;
        let reviewingEdit = false;
        let rowsScheme, starterCountry;
        let allControls = [];
        let readControl = null;
        let changedControl = false;
        let changedWords = false;
        let busy = false;
        let draftTimer;
        let queue = Promise.resolve(true);

        const {element, button, optionText, labelField, input, select, kindTable, picker, personInput} = guidedFields(labels);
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
        function rowEditor(target, columns, rows, initial, maxRows = 600, kindName = "") {
            const entries = element("div", undefined, "cs-pack-rows");
            target.append(entries);
            function appendRow(values) {
                const row = element("div", undefined, "cs-pack-row");
                const fields = columns.map(column => {
                    const field = column.choices ? select(column.choices, values[column.key])
                        : input(column, values[column.key]);
                    if (kindName) field.setAttribute("aria-label", kindName + ": " + column.label);
                    row.append(labelField(column.label, field));
                    return [column, field];
                });
                row.read = () => Object.fromEntries(fields.map(([column, field]) =>
                    [column.key, column.type === "checkbox" ? field.checked : column.numeric && field.value !== "" ? Number(field.value) : field.value]));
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
            const add = button(kindName ? labels.add_step : labels.add, () => {
                if (entries.childElementCount >= maxRows) return;
                appendRow({}).focus();
                markControl();
            });
            if (kindName) {
                const actions = element("div", undefined, "cs-leave-step-actions");
                add.className = "pbgs-btn pbgs-btn--sm";
                actions.append(add);
                target.append(actions);
            } else target.append(add);
            return () => Array.from(entries.children, row => row.read());
        }
        // All per-kind controls share the same sticky columns, card layout and
        // native picker. Use a wrapping label for long translated choices.
        function peopleTable(target, choices, value, holders) {
            const rows = [...(value || [])].map(row => structuredClone(row));
            const table = kindTable(target, holders ? [labels.role, labels.people] : [labels.away, labels.cover],
                [185, 260]);
            const names = choices.names;
            const cards = new Map();
            function append(row, info) {
                const card = element("section", undefined, "cs-leave-row cs-people-row");
                const name = element("div", undefined, "cs-leave-name");
                const body = element("div", undefined, "cs-leave-cell");
                card.append(name, body);
                table.append(card);
                cards.set(row, card);
                function person(label, key, parent = body) {
                    const field = personInput(row[key], names, v => row[key] = v);
                    field.dataset.approvalField = key;
                    parent.append(labelField(label, field));
                }
                function remove() {
                    rows.splice(rows.indexOf(row), 1);
                    card.remove();
                    markControl();
                }
                if (holders) {
                    name.append(element("strong", info.label), element("small", info.note));
                    const area = select(choices.scopes, row.scope || "");
                    area.dataset.approvalField = "scope";
                    area.options[0].remove();
                    area.value = row.scope || "";
                    const today = element("small");
                    const showToday = () => {
                        row.scope = area.value;
                        const holders = info.today?.[row.scope]?.join(" · ") || labels.nobody;
                        today.textContent = labels.today.replace("%s", () => holders);
                    };
                    area.addEventListener("input", showToday);
                    showToday();
                    name.append(today);
                    name.append(labelField(labels.area, picker(area)));
                    const mode = select({keep: labels.noChange, assign: labels.assign, clear: labels.nobody},
                        row.clear ? "clear" : row.keep ? "keep" : "assign");
                    mode.options[0].remove();
                    body.append(labelField(labels.people, picker(mode)));
                    const fields = element("div", undefined, "cs-route-fields");
                    body.append(fields);
                    const update = () => {
                        row.keep = mode.value === "keep";
                        row.clear = mode.value === "clear";
                        fields.hidden = row.keep || row.clear;
                        if (row.keep) delete card.dataset.peopleRow;
                    };
                    update();
                    mode.addEventListener("input", update);
                    if (info.pool) {
                        const list = element("div", undefined, "cs-route-fields");
                        list.dataset.approvalField = "people";
                        const members = (row.people || [""]).map(person => ({person}));
                        const member = item => {
                            const entry = element("div", undefined, "cs-route-pair");
                            entry.append(labelField(labels.member, personInput(item.person, names, v => item.person = v)),
                                button(labels.remove, () => {
                                    members.splice(members.indexOf(item), 1);
                                    entry.remove();
                                    markControl();
                                }));
                            list.append(entry);
                        };
                        members.forEach(member);
                        row.members = members;
                        fields.append(list, button(labels.addMember, () => {
                            const item = {};
                            members.push(item);
                            member(item);
                            list.lastChild.querySelector("input").focus();
                        }));
                    } else {
                        person(labels.holder, "holder", fields);
                        person(labels.backup, "backup", fields);
                    }
                    if (Object.keys(choices.scopes).length > 1) {
                        name.append(button(labels.addArea, () => {
                            const extra = {role: row.role, scope: "", keep: true};
                            rows.push(extra);
                            const next = append(extra, info);
                            card.after(next);
                            next.querySelector("select").focus();
                        }));
                    }
                } else {
                    person(labels.away, "principal", name);
                    person(labels.cover, "delegate", name);
                    const dates = element("div", undefined, "cs-route-pair");
                    for (const [key, text] of [["date_from", labels.from], ["date_to", labels.to]]) {
                        const field = input({type: "date"}, row[key]);
                        field.dataset.approvalField = key;
                        field.addEventListener("input", () => row[key] = field.value);
                        dates.append(labelField(text, field));
                    }
                    const roles = element("details");
                    roles.dataset.approvalField = "roles";
                    const title = element("summary");
                    roles.append(title);
                    const boxes = [];
                    const allRoles = input({type: "checkbox"}, row.roles === "all");
                    roles.append(labelField(choices.all, allRoles));
                    for (const [key, label] of Object.entries(choices.roles)) {
                        const check = input({type: "checkbox"}, Array.isArray(row.roles) && row.roles.includes(key));
                        boxes.push({check, key});
                        roles.append(labelField(label, check));
                    }
                    function update() {
                        for (const {check} of boxes) check.disabled = allRoles.checked;
                        row.roles = allRoles.checked ? "all" : boxes.filter(b => b.check.checked).map(b => b.key);
                        title.textContent = allRoles.checked ? choices.all :
                            row.roles.map(k => choices.roles[k]).join(", ") || labels.pickRoles;
                    }
                    update();
                    roles.addEventListener("input", update);
                    const reason = element("textarea");
                    reason.dataset.approvalField = "reason";
                    reason.rows = 2;
                    reason.value = row.reason || "";
                    reason.addEventListener("input", () => row.reason = reason.value);
                    body.append(dates, roles, labelField(labels.reason, reason), button(labels.remove, remove));
                }
                return card;
            }
            if (holders) {
                for (const [role, info] of Object.entries(choices.roles)) {
                    const matches = rows.filter(row => row.role === role);
                    for (const scope of new Set(["", ...Object.keys(info.today || {})])) {
                        if (matches.some(row => (row.scope || "") === scope)) continue;
                        const row = {role, scope, keep: true};
                        matches.push(row);
                        rows.push(row);
                    }
                    for (const row of matches) append(row, info);
                }
                if (!Object.keys(choices.roles).length) target.append(element("p", labels.noRoles));
            } else {
                if (!rows.length) rows.push({});
                rows.forEach(row => append(row));
                target.append(button(labels.addCover, () => {
                    const row = {};
                    rows.push(row);
                    append(row).querySelector("input").focus();
                    markControl();
                }));
            }
            return () => rows.filter(row => !row.keep).map((row, index) => {
                const card = cards.get(row);
                if (card) {
                    card.dataset.peopleRow = index;
                    card.querySelectorAll('[data-approval-field="people"] input').forEach((field, position) => {
                        field.dataset.approvalField = "member-" + position;
                    });
                }
                if (!holders || !choices.roles[row.role]) return row;
                const base = {role: row.role, scope: row.scope || ""};
                if (row.clear) return {...base, clear: true};
                if (row.members) return {...base, people: row.members.map(item => item.person)};
                return {...base, holder: row.holder, backup: row.backup || false};
            });
        }

        function routeTable() {
            const editable = view.routes.filter(line => !line.fixed);
            const dirtyRows = new Set();
            const incomplete = new Set();
            const fields = new Map();
            const groups = new Map();
            const editor = element("div", undefined, "cs-route-editor");
            const summary = element("section");
            let reviewing = false;
            none.hidden = keep.hidden = find("[data-pack-words-box]").hidden = true;
            content.append(editor, summary);
            const filters = element("div", undefined, "cs-route-tools");
            const search = input({type: "search"});
            const changedOnly = input({type: "checkbox"});
            changedOnly.setAttribute("role", "switch");
            filters.append(labelField(labels.find, search), labelField(labels.onlyChanged, changedOnly));
            editor.append(element("p", labels.routeLead), filters);
            const table = kindTable(editor, [labels.request, labels.decision], [210, 256]);
            const empty = element("p", labels.noResults);
            editor.append(empty);
            const warning = element("div", undefined, "cs-route-warning");
            warning.setAttribute("role", "status");
            const message = element("span");
            const firstIncomplete = () => incomplete.values().next().value;
            warning.append(message, button(labels.showIt, () => reveal(firstIncomplete())));
            submit.before(warning);
            function reveal(line) {
                if (!line) return;
                if (questionList?.open) questionList.close();
                search.value = "";
                changedOnly.checked = false;
                filter();
                const {error, choice} = fields.get(line);
                choice.focus({preventScroll: true});
                error.scrollIntoView({block: "center"});
            }
            function checkSubmit() {
                const first = firstIncomplete();
                submit.disabled = busy || !!first;
                warning.hidden = !first;
                const reason = first ? labels.incomplete.replace("%s", () => first.name) : "";
                if (message.textContent !== reason) message.textContent = reason;
            }
            function filter() {
                const term = search.value.trim().toLocaleLowerCase();
                let visible = 0;
                for (const {title, items} of groups.values()) {
                    let count = 0;
                    for (const line of items) {
                        const show = [line.name, line.group, line.current].join(" ").toLocaleLowerCase().includes(term) &&
                            (!changedOnly.checked || (!line.fixed && line.value.mode !== "keep"));
                        fields.get(line).card.hidden = !show;
                        if (show) count++;
                    }
                    title.hidden = !count;
                    visible += count;
                }
                empty.hidden = !!visible;
            }
            filters.addEventListener("input", filter);
            function problem(line) {
                const {mode, steps, limit} = line.value;
                if (mode === "words") return line.words.trim() ? "" : labels.tell;
                if (mode !== "steps") return "";
                const valid = s => s?.who && (s.who !== "person" || s.person) && (s.who !== "role" || s.role);
                const key = s => {
                    let person = s.person;
                    if (typeof person === "string") {
                        const matches = Object.entries(line.names).filter(([, name]) =>
                            name.toLocaleLowerCase() === person.toLocaleLowerCase());
                        if (matches.length === 1) person = Number(matches[0][0]);
                    }
                    return JSON.stringify([s.who, s.role, person]).toLowerCase();
                };
                if (line.options.money && new Set(steps.filter(valid).map(key)).size < 2) return labels.second;
                if (!steps.length || !steps.every(valid)) return labels.pickStep;
                const allSteps = limit ? [...steps, limit.step] : steps;
                if (limit) {
                    const spec = line.options.facts[limit.fact];
                    if (!valid(limit.step) || !spec || limit.value == null) return labels.checkLimit;
                    const preview = spec.currency && moneyPreview(limit.value, spec, labels.money, document.documentElement.lang);
                    if (preview?.error) return preview.error;
                    const value = preview?.value ?? limit.value;
                    if (value >= 1e15 || value < 0 || (spec.type === "int" && !Number.isInteger(value))) return labels.checkLimit;
                }
                if (allSteps.some((s, i) => i && key(s) === key(allSteps[i - 1]))) return labels.different;
                return "";
            }
            function check(line) {
                const {card, error, copy} = fields.get(line);
                const issue = problem(line);
                error.textContent = issue;
                error.hidden = !issue;
                card.classList.toggle("cs-route-changed", line.value.mode !== "keep");
                copy.hidden = line.value.mode !== "steps";
                copy.disabled = !!issue;
                if (issue) incomplete.add(line);
                else incomplete.delete(line);
                checkSubmit();
            }
            let copyReport;
            let undoReport;
            function clearCopy() {
                copyReport?.replaceChildren();
                undoReport?.remove();
                copyReport = undoReport = null;
            }
            function dismissRoute(line) {
                if (!line.usual) return;
                const {card} = fields.get(line);
                card.querySelector(".cs-usual")?.remove();
                card.querySelector(".cs-leave-cell").hidden = false;
                line.restore_usual = line.usual;
                delete line.usual;
                fields.get(line).alternative.hidden = false;
            }
            function touch(line) {
                clearUsualResult(page);
                dismissRoute(line);
                clearCopy();
                syncChoice(line);
                check(line);
                dirtyRows.add(line);
                clearTimeout(draftTimer);
                draftTimer = setTimeout(flush, 750);
            }
            function syncChoice(line) {
                const {choice} = fields.get(line);
                choice.value = approvalChoice(line.value, line.options);
                choice.dispatchEvent(new Event("change"));
            }
            function stepField(line, step, title, key) {
                const box = element("div", undefined, "cs-route-fields");
                box.dataset.approvalField = key;
                const {who, roles} = line.options;
                const options = {...who};
                delete options.role;
                for (const [key, role] of Object.entries(roles)) {
                    options["role:" + key] = [role.label, role.note].filter(Boolean).join(" · ");
                }
                const field = select(options, step.role ? "role:" + step.role : step.who);
                const name = element("div");
                function person() {
                    name.replaceChildren();
                    name.hidden = step.who !== "person";
                    if (!name.hidden) {
                        const text = personInput(step.person, line.names, v => step.person = v);
                        const missing = element("small", [line.name, title, labels.fullName].join(" — "), "cs-route-error");
                        const validate = () => {
                            missing.hidden = !!text.value.trim();
                            text.setAttribute("aria-invalid", String(!missing.hidden));
                        };
                        validate();
                        text.addEventListener("input", validate);
                        name.append(labelField(labels.fullName, text), missing);
                    }
                }
                field.addEventListener("input", () => {
                    delete step.person;
                    delete step.role;
                    if (field.value.startsWith("role:")) {
                        step.who = "role";
                        step.role = field.value.slice(5);
                    } else step.who = field.value;
                    person();
                });
                person();
                box.append(labelField(title, picker(field)), name);
                return box;
            }
            function draw(line) {
                const {body} = fields.get(line);
                const {steps, limit, mode} = line.value;
                body.replaceChildren();
                syncChoice(line);
                if (mode === "words") {
                    const text = element("textarea");
                    text.rows = 3;
                    text.maxLength = 12000;
                    text.value = line.words;
                    text.addEventListener("input", () => line.words = text.value);
                    body.append(labelField(labels.tell, text));
                    if (line.sent) body.append(element("small", labels.sent));
                } else if (mode === "steps") {
                    steps.forEach((step, index) => {
                        const entry = stepField(line, step, labels.step.replace("%s", index + 1), "step-" + index);
                        if (steps.length > 1) entry.append(button(labels.remove, () => {
                            steps.splice(index, 1);
                            draw(line);
                            touch(line);
                            body.querySelector("select").focus();
                        }));
                        body.append(entry);
                    });
                    if (steps.length < line.options.max_steps) body.append(button(labels.add_step, () => {
                        steps.push({});
                        draw(line);
                        touch(line);
                        body.children[steps.length - 1].querySelector("select").focus();
                    }));
                    const facts = line.options.facts;
                    if (Object.keys(facts).length) {
                        const enable = input({type: "checkbox"}, !!limit);
                        enable.addEventListener("input", () => {
                            if (enable.checked) line.value.limit = {fact: Object.keys(facts)[0], step: {}};
                            else delete line.value.limit;
                            draw(line);
                            body.querySelector("input[type=checkbox]").focus();
                            touch(line);
                        });
                        body.append(labelField(labels.addLimit, enable));
                        if (limit) {
                            const fact = select(facts, limit.fact);
                            const number = input({type: "text"}, limit.value);
                            number.dataset.approvalField = "limit";
                            const unit = element("span");
                            const help = element("small");
                            const pair = element("div", undefined, "cs-route-pair");
                            pair.append(labelField(labels.over, number), unit);
                            const hint = moneyHint(number);
                            function setUnit() {
                                const spec = facts[limit.fact];
                                unit.textContent = spec?.unit || "";
                                hint.hidden = !spec?.currency;
                                number.type = spec?.currency ? "text" : "number";
                                number.min = "0";
                                number.step = spec?.type === "int" ? "1" : "any";
                                const value = spec?.currency ? showMoney(number, hint, spec, labels.money, limit.value) : number.valueAsNumber;
                                help.textContent = limitHelp(labels.more, value, spec, document.documentElement.lang.replace("_", "-"));
                                help.hidden = !help.textContent;
                                if (spec?.currency) limit.currency = spec.unit;
                                else delete limit.currency;
                            }
                            setUnit();
                            fact.addEventListener("input", () => {
                                if (facts[limit.fact]?.unit !== facts[fact.value]?.unit) {
                                    number.value = "";
                                    limit.value = null;
                                    number.removeAttribute("aria-invalid");
                                }
                                limit.fact = fact.value;
                                setUnit();
                            });
                            number.addEventListener("input", () => {
                                limit.value = number.value === "" ? null : facts[limit.fact]?.currency ? number.value : Number(number.value);
                                setUnit();
                            });
                            body.append(labelField(labels.measure, picker(fact)), pair, help,
                                stepField(line, limit.step, labels.extra, "extra"));
                        }
                    }
                }
                check(line);
            }
            function copy(line) {
                const {steps, limit} = line.value;
                clearCopy();
                const skipped = [];
                const targets = [];
                for (const target of view.routes) {
                    if (line === target) continue;
                    const options = target.options;
                    let reason = target.fixed;
                    if (!reason && target.value.mode === "attention") reason = target.error || labels.attention;
                    if (!reason && target.value.mode !== "keep") reason = labels.existing;
                    if (!reason && [...steps, ...(limit ? [limit.step] : [])].some(step =>
                        !options.who[step.who] || (step.role && !options.roles[step.role]))) reason = labels.unavailable;
                    if (!reason && limit) {
                        const spec = options.facts[limit.fact];
                        if (!spec || spec.unit !== line.options.facts[limit.fact].unit ||
                            (!spec.currency && spec.type === "int" && !Number.isInteger(limit.value))) reason = labels.noLimit;
                    }
                    if (!reason) reason = problem({...target, value: line.value, names: line.names});
                    if (reason) skipped.push(target.name + " — " + reason);
                    else targets.push(target);
                }
                const {report, copy: trigger} = fields.get(line);
                copyReport = report;
                const count = targets.length;
                report.append(element("strong", labels.willChange.replace("%s", count)));
                const names = element("ul");
                for (const target of targets) names.append(element("li", target.name));
                report.append(names);
                if (skipped.length) {
                    const details = element("details");
                    details.open = true;
                    details.append(element("summary", labels.skipped.replace("%s", skipped.length)));
                    for (const text of skipped) details.append(element("p", text));
                    report.append(details);
                }
                const cancel = () => { report.replaceChildren(); trigger.focus(); };
                if (count) report.append(button(labels.copyCount.replace("%s", count), () => {
                    const previous = targets.map(target => [target, target.value, target.names]);
                    for (const target of targets) {
                        target.value = structuredClone(line.value);
                        target.names = {...target.names, ...line.names};
                        draw(target);
                        touch(target);
                    }
                    filter();
                    undoReport = element("div");
                    undoReport.setAttribute("role", "status");
                    report.before(undoReport);
                    const undo = button(labels.undoCopy, () => {
                        for (const [target, value, names] of previous) {
                            Object.assign(target, {value, names});
                            draw(target);
                            touch(target);
                        }
                        filter();
                        cancel();
                    });
                    undoReport.append(element("p", labels.copied.replace("%s", count)), undo);
                    undo.focus();
                }));
                report.append(button(labels.cancelCopy, cancel));
            }
            for (const line of view.routes) {
                if (!groups.has(line.group)) {
                    const title = element("h3", line.group, "cs-route-group");
                    groups.set(line.group, {title, items: []});
                    table.append(title);
                }
                groups.get(line.group).items.push(line);
                const card = element("section", undefined, "cs-leave-row");
                card.dataset.routeId = line.id;
                const name = element("div", undefined, "cs-leave-name");
                name.append(element("strong", line.name));
                if (!line.leave) name.append(element("span", labels.today.replace("%s", () => line.current)));
                if (line.status) name.append(element("span", line.status, line.usual_kept ? "cs-kept-status" : ""));
                if (line.usual_kept) {
                    const kept = element("small", labels.keptUsual);
                    kept.dataset.usualKept = "";
                    name.append(kept);
                    if (line.kept_text && line.current !== line.kept_text) name.append(element("p", line.kept_text));
                }
                const cell = element("div", undefined, "cs-leave-cell");
                card.append(name, cell);
                table.append(card);
                if (line.fixed) {
                    card.classList.add("cs-leave-fixed");
                    const reason = element(line.leave ? "a" : "p", line.fixed);
                    if (line.leave) {
                        reason.textContent = labels.today.replace("%s", () => line.fixed);
                        reason.href = "/client-setup/answers?question=" + line.id;
                        reason.className = "cs-link";
                        reason.dataset.questionLink = "";
                    }
                    cell.append(reason);
                    if (line.note) cell.append(element("strong", labels.yourNote), element("p", line.note, "cs-sentence"));
                    if (line.restore) {
                        const restore = button(labels.restore, async () => {
                            if (!await beforeLeaving()) return;
                            editor.inert = busy = true;
                            try {
                                const restored = await post("routes_restore", [line]);
                                if (restored) refreshAnswers(restored.page);
                            } finally {
                                editor.inert = busy = false;
                            }
                        });
                        cell.append(restore);
                    }
                    fields.set(line, {card});
                    continue;
                }
                if (line.words) line.value = {mode: "words"};
                else if (!line.value.mode) line.value = {mode: "steps", steps: [{}]};
                else if (line.value.mode === "steps" && !line.value.steps?.length) line.value.steps = [{}];
                const {who, mode, roles, money} = line.options;
                const choices = {keep: mode.keep};
                if (line.error) choices.attention = labels.attention;
                if (who.manager && !money) choices.manager = who.manager;
                if (who.manager && roles.hr_lead) choices.hr = labels.then.replace("%s", () => roles.hr_lead.label);
                Object.assign(choices, {steps: labels.custom, none: mode.none, words: labels.none});
                const choice = select(choices, line.value.mode);
                choice.options[0].remove();
                if (line.error) choice.querySelector('[value="attention"]').disabled = true;
                choice.setAttribute("aria-label", line.name);
                const body = element("div", undefined, "cs-route-fields");
                const error = element("p", "", "cs-route-error");
                error.setAttribute("role", "status");
                const report = element("div", undefined, "cs-copy-report");
                report.setAttribute("role", "status");
                const copyButton = button(labels.copy, () => copy(line));
                const alternative = button(labels.restoreUsual, async () => {
                    if (await flush() && line.restore_usual) {
                        submitUsual(line.restore_usual.area, [{id: line.id, token: line.restore_usual.token}], "usual_restore");
                    }
                });
                alternative.classList.add("cs-usual-return");
                alternative.hidden = !line.restore_usual;
                fields.set(line, {card, body, choice, error, copy: copyButton, report, alternative});
                if (line.error) cell.append(element("p", line.error, "cs-route-error"));
                if (line.earlier) cell.append(element("strong", labels.earlier), element("p", line.earlier));
                cell.append(picker(choice), body, error, copyButton, report, alternative);
                if (line.usual) {
                    const offer = element("div", undefined, "cs-usual pbgs-col");
                    const keepOne = button(labels.keepUsual, () => submitUsual(line.usual.area,
                        [{id: line.id, token: line.usual.token}]));
                    keepOne.className = "pbgs-btn pbgs-btn--pri";
                    offer.append(element("strong", labels.usual), element("p", line.usual.text, "cs-sentence"),
                        keepOne, button(labels.chooseOther, () => {
                            offer.hidden = true;
                            cell.hidden = alternative.hidden = false;
                            line.restore_usual = line.usual;
                            choice.focus();
                        }));
                    cell.hidden = true;
                    card.append(offer);
                }
                if (line.note) cell.append(element("strong", labels.yourNote), element("p", line.note, "cs-sentence"));
                if (line.options.currency_warning) cell.append(element("small", line.options.currency_warning));
                card.addEventListener("reveal", () => {
                    if (reviewing) showEditor();
                    if (card.hidden) reveal(line);
                });
                choice.addEventListener("input", () => {
                    const mode = choice.value;
                    if (mode !== "words") {
                        line.words = "";
                        line.sent = false;
                    }
                    if (["manager", "hr", "steps"].includes(mode)) {
                        const steps = mode === "steps" ? [{}] : [{who: "manager"}];
                        if (mode === "hr") steps.push({who: "role", role: "hr_lead"});
                        line.value = {mode: "steps", steps};
                    } else line.value = {mode};
                    draw(line);
                });
                card.addEventListener("input", () => {
                    if (line.error) { cell.firstChild.remove(); delete line.error; }
                    touch(line);
                    if (changedOnly.checked && line.value.mode === "keep") filter();
                });
                draw(line);
            }
            function posted(line) {
                const data = {id: line.id, token: line.token};
                if (line.restore) return data;
                if (line.usual) data.usual_token = line.usual.token;
                return line.value.mode === "words" ? {...data, words: line.words} : {...data, value: line.value};
            }
            async function post(action, items) {
                const form = new FormData();
                form.set("action", action);
                form.set("value", JSON.stringify({rows: items.map(posted)}));
                saving(true);
                const retry = action === "routes_restore" ? () => fields.get(items[0]).card.querySelector("button").click()
                    : action === "routes_draft" ? flush : () => submit.click();
                const result = await request("/client-setup/answers/save", form, retry);
                if (result?.tokens) for (const item of items) {
                    item.token = result.tokens[item.id] || item.token;
                    if (action === "routes_draft") {
                        removeUsualOffer(page, item.id, false);
                        item.restore_usual = result.alternatives?.[item.id];
                        fields.get(item).alternative.hidden = !item.restore_usual;
                        fields.get(item).card.querySelectorAll("[data-usual-kept], .cs-kept-status").forEach(node => node.remove());
                    }
                }
                if (action === "routes_draft" && result && !page.querySelector(".cs-leave-row .cs-usual")) {
                    removeUsualOffer(page, question);
                }
                saving(false, !!result);
                if (!result && !find("[data-error]").hidden) find("[data-error]").scrollIntoView({block: "center"});
                return result;
            }
            async function flush() {
                clearTimeout(draftTimer);
                queue = queue.then(async () => {
                    const items = [...dirtyRows].filter(item => !problem(item));
                    if (!items.length) return true;
                    items.forEach(item => dirtyRows.delete(item));
                    if (await post("routes_draft", items)) return true;
                    items.forEach(item => dirtyRows.add(item));
                    return false;
                });
                return queue;
            }
            function showEditor() {
                reviewing = false;
                editor.hidden = false;
                summary.hidden = change.hidden = true;
                submit.hidden = !editable.length;
                submit.textContent = labels.submit;
                filter();
            }
            change.addEventListener("click", () => { showEditor(); search.focus(); });
            submit.addEventListener("click", async () => {
                if (busy || incomplete.size) return;
                busy = submit.disabled = true;
                clearTimeout(draftTimer);
                editor.inert = change.disabled = true;
                try {
                    if (!await flush()) return;
                    const result = await post(reviewing ? "routes_confirm" : "routes_preview", editable);
                    if (!result) return;
                    if (reviewing) {
                        refreshAnswers(result.page);
                        return;
                    }
                    reviewing = editor.hidden = true;
                    summary.hidden = change.hidden = false;
                    summary.replaceChildren(element("h2", labels.review));
                    lines(result.lines, summary);
                    submit.textContent = labels.confirm;
                    summary.tabIndex = -1;
                    summary.focus();
                } finally {
                    busy = submit.disabled = editor.inert = change.disabled = false;
                }
            });
            showEditor();
            if (view.confirmed && location.hash !== "#cs-edit-answer") {
                editor.hidden = submit.hidden = true;
                summary.hidden = change.hidden = false;
                summary.append(element("h2", labels.done, "cs-pack-status"));
                lines(view.summary, summary);
            }
            async function beforeLeaving() {
                if (busy || !await flush()) return false;
                // A partial line cannot be saved by the route pack. Show it
                // before following a link, even if a filter has hidden it.
                if (!incomplete.size) return true;
                reveal(firstIncomplete());
                return false;
            }
            return {flush: beforeLeaving};
        }
        function leaveTable(target, choices, value) {
            const columns = choices.columns.filter(column => !choices.new || column.key !== "name");
            const extras = columns.filter(column => column.advanced);
            const regular = columns.filter(column => !column.advanced);
            const measure = document.createElement("canvas").getContext("2d");
            measure.font = getComputedStyle(root).font;
            const textWidth = value => Math.ceil(measure.measureText(value).width);
            const widths = [120, ...regular.map(column => {
                if (column.type === "list") return 260;
                if (column.type === "month") return 155;
                if (column.type !== "choice" && column.type !== "yes_no") return 96;
                const options = column.type === "yes_no" ? [labels.yes, labels.no] :
                    Object.values(column.choices).map(optionText);
                // Include the displayed current-value prefix and the indicator.
                return Math.max(105, Math.min(245, Math.max(...options.map(option =>
                    textWidth(labels.current_value.replace("%s", () => option))), textWidth(labels.not_decided)) + 40));
            })];
            const table = kindTable(target, [labels.leave_kind, ...regular.map(column => column.label)], widths);
            const readers = [];
            const rows = Array.isArray(value) ? value.filter(row => row && typeof row === "object") : [];
            function addRow(info, previous = {}) {
                const row = element("div", undefined, "cs-leave-row");
                const title = element("div", undefined, "cs-leave-name");
                const isNew = info.id === false;
                let name;
                if (isNew) {
                    name = input({type: "text"}, previous.name);
                    name.maxLength = 200;
                    title.append(labelField(labels.leave_kind, name));
                } else {
                    title.append(element("strong", info.name));
                    if (info.status) title.append(element("small", info.status));
                }
                row.append(title);
                const advanced = element("div", undefined, "cs-leave-extra");
                const cells = {};
                const dirty = new Set(Object.keys(previous));
                const reasons = new Set(columns.map(column => info.fixed?.[column.key]));
                const rowReason = reasons.size === 1 && !Object.keys(info.conditional || {}).length ? [...reasons][0] : "";
                for (const column of columns) {
                    const key = column.key;
                    const initial = previous[key];
                    const current = info.values?.[key];
                    const box = element("div", undefined, "cs-leave-cell");
                    let field, read;
                    if (column.type === "list") {
                        const group = element("div");
                        read = rowEditor(group, column.columns.map(c => ({...c, numeric: true, step: c.integer ? 1 : 0.01})),
                            initial ?? current ?? [], [], 60, info.name);
                        field = group;
                        const markList = () => dirty.add(key);
                        group.querySelector(".cs-leave-step-actions").append(button(labels.no_extra_days, () => {
                            group.querySelector(".cs-pack-rows").replaceChildren();
                            markList();
                            markControl();
                        }));
                        group.addEventListener("input", markList);
                        group.addEventListener("click", event => {
                            if (event.target.closest("button")) markList();
                        }, true);
                    } else if (column.type === "choice" || column.type === "yes_no") {
                        const options = column.type === "yes_no" ? {true: labels.yes, false: labels.no} : column.choices;
                        const available = Object.fromEntries(Object.entries(options).filter(([k]) =>
                            !(info.excluded?.[key] || []).map(String).includes(k)));
                        field = select(available, initial);
                        if (initial === undefined && Object.hasOwn(options, String(current))) {
                            field.options[0].textContent = labels.current_value.replace("%s", () => optionText(options[String(current)]));
                        } else if (initial === undefined && current === "unconfigured") {
                            field.options[0].textContent = labels.not_decided;
                        }
                        read = () => field.value === "" ? undefined :
                            column.type === "yes_no" ? field.value === "true" : field.value;
                    } else {
                        const defaultValue = column.explicit || (column.type === "month" && info.month_default) ? "" : current;
                        field = input(column.type === "number" ? {...column, step: column.integer ? 1 : 0.01} : column, initial ?? defaultValue);
                        if (column.type === "month") field.value = String(initial ?? defaultValue ?? "").slice(0, 7);
                        read = () => field.value === "" ? undefined :
                            column.type === "number" ? Number(field.value) : field.value;
                    }
                    field.addEventListener("input", () => dirty.add(key));
                    field.addEventListener("change", () => dirty.add(key));
                    const label = element(column.type === "list" ? "div" : "label", undefined, "cs-leave-field");
                    label.append(element("span", column.label, "cs-leave-cell-label"));
                    label.append(field.tagName === "SELECT" ? picker(field) : field);
                    if (column.type !== "list" && !isNew) field.setAttribute("aria-label", info.name + " · " + column.label);
                    box.append(label);
                    const note = element("small");
                    box.append(note);
                    if (column.zero) box.append(element("small", "0 = " + column.zero));
                    cells[key] = {column, field, read, note, box};
                    (column.advanced ? advanced : row).append(box);
                }
                function refresh() {
                    const selected = key => cells[key]?.read() ?? info.values?.[key];
                    for (const [key, cell] of Object.entries(cells)) {
                        const condition = info.conditional?.[key];
                        let reason = info.fixed?.[key];
                        if (condition && condition.values.includes(selected(condition.key))) reason ||= condition.reason;
                        else if (condition && reason === condition.reason) reason = "";
                        if (cell.column.requires && Object.entries(cell.column.requires).some(([k, v]) => selected(k) !== v)) {
                            reason ||= cell.column.requires_reason;
                        }
                        const unavailable = Boolean(reason);
                        cell.field.querySelectorAll?.("input,select,button").forEach(control => {
                            control.disabled = unavailable;
                            if (control.tagName === "BUTTON") {
                                if (unavailable) control.setAttribute("aria-disabled", "true");
                                else control.removeAttribute("aria-disabled");
                            }
                        });
                        if ("disabled" in cell.field) cell.field.disabled = unavailable;
                        cell.box.classList.toggle("cs-leave-fixed", unavailable);
                        cell.note.textContent = reason && reason !== rowReason ? reason :
                            !unavailable && cell.column.type === "month" && !cell.field.value && dirty.has("earning") ?
                                info.month_default || "" : "";
                        if (unavailable) {
                            dirty.delete(key);
                            if (cell.column.explicit || (cell.column.type === "month" && info.month_default)) {
                                cell.field.value = "";
                            }
                        }
                    }
                }
                row.addEventListener("input", refresh);
                row.addEventListener("change", refresh);
                if (extras.length) row.append(advanced);
                if (rowReason || info.why || (isNew && choices.pay_question)) {
                    const note = element("p", rowReason || info.why || "", "cs-leave-reason");
                    if (view.question_ids?.includes(choices.pay_question) && (isNew || (!rowReason && info.why))) {
                        const link = element("a", labels.pay_question, "cs-link");
                        link.href = "/client-setup/answers?question=" + choices.pay_question;
                        link.dataset.questionLink = "";
                        note.append(" ", link);
                    } else if (isNew && !view.question_ids?.includes(choices.pay_question)) {
                        note.append(" ", labels.pay_after_save);
                    }
                    row.append(note);
                }
                if (isNew) {
                    row.append(button(labels.remove, () => { row.remove(); markControl(); }));
                }
                table.append(row);
                refresh();
                readers.push(() => {
                    if (!row.isConnected) return null;
                    if (choices.new) {
                        if (isNew) return name.value.trim() ? {id: false, name: name.value, on: false} : null;
                        return dirty.has("on") && cells.on.read() !== undefined ?
                            {id: info.id, name: info.name, on: cells.on.read()} : null;
                    }
                    const changes = {};
                    for (const [key, cell] of Object.entries(cells)) {
                        if (!dirty.has(key)) continue;
                        if (cell.box.classList.contains("cs-leave-fixed")) continue;
                        const answer = cell.read();
                        if (answer !== undefined) changes[key] = answer;
                    }
                    return Object.keys(changes).length ? {id: info.id, ...changes} : null;
                });
            }
            for (const info of choices.rows) addRow(info, rows.find(row => row.id === info.id));
            if (choices.new) {
                for (const row of rows.filter(row => row.id === false)) addRow({id: false, ...choices.new}, row);
                target.append(button(labels.add_kind, () => {
                    addRow({id: false, ...choices.new});
                    table.lastElementChild.querySelector("input").focus();
                }));
            }
            if (extras.length) {
                const toggle = element("button", labels.more_leave, "cs-link");
                toggle.type = "button";
                toggle.setAttribute("aria-expanded", "false");
                toggle.addEventListener("click", () => {
                    const open = table.classList.toggle("cs-leave-expanded");
                    toggle.setAttribute("aria-expanded", String(open));
                });
                target.insertBefore(toggle, table);
                if (rows.some(row => extras.some(column => column.key in row))) toggle.click();
            }
            return () => readers.map(read => read()).filter(Boolean);
        }
        function starterChoices(target, rows, value) {
            const fields = [];
            for (const row of rows) {
                const field = input({type: "checkbox"}, (value || []).includes(row.key));
                field.disabled = row.made;
                if (row.made) field.checked = true;
                const label = labelField(row.name, field);
                label.className = "cs-pack-choice";
                label.prepend(field);
                if (row.made) label.append(element("small", labels.already_made));
                target.append(label);
                fields.push([row, field]);
            }
            return () => fields.filter(([row, field]) => !row.made && field.checked).map(([row]) => row.key);
        }
        function describe(step, value) {
            if (value === undefined) return "";
            const choices = step.choices;
            if (step.control === "one") {
                const key = choices.yes && typeof value === "boolean" ? (value ? "yes" : "no") : value;
                return optionText(choices[key]) || "";
            }
            if (step.control === "several") return value === "all" ? choices.all :
                (Array.isArray(value) ? value.map(key => choices[key]).filter(Boolean).join(", ") : "");
            if (step.control === "ordered") return value.length ? value.map(row => choices.kinds[row.kind]).filter(Boolean).join(" → ") : choices.empty;
            if (step.control === "optional_number") return value === false ? choices.off : String(value);
            if (step.control === "number" && view.time_page && value !== "" && Number.isFinite(Number(value))) {
                return Number(value).toLocaleString(document.documentElement.lang.replace("_", "-") || undefined,
                    {useGrouping: false, maximumFractionDigits: 20});
            }
            if (["number", "time"].includes(step.control)) return String(value);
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
            target.dataset.timeStep = step.id;
            const choices = step.choices;
            const raw = view.value[step.id] ?? view.initial[step.id];
            const value = step.control === "one" && choices.yes && typeof raw === "boolean" ? (raw ? "yes" : "no") : raw;
            if (timeTables.has(step.control)) {
                return timeControl(target, step, value, labels, markControl);
            }
            if (step.control === "time" || step.control === "number") {
                const field = input({type: step.control, step: choices.whole === false ? "any" : undefined, ...choices}, value);
                field.dataset.box = step.id;
                if (step.control === "time" || Object.hasOwn(choices, "whole")) {
                    field.setAttribute("aria-label", step.question);
                    target.append(field);
                } else {
                    target.append(labelField(step.question, field));
                }
                return () => field.value;
            }
            if (["approval_holders", "approval_cover"].includes(step.control)) {
                return peopleTable(target, choices, value, step.control === "approval_holders");
            }
            if (step.control === "leave_table") return leaveTable(target, choices, value);
            if (step.control === "leave_starters") return starterChoices(target, choices, value);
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
                    field.dataset.box = step.id;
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
            // A control without a renderer must never fall through to the
            // shift editor or replace an existing draft with empty rows.
            if (step.control !== "rows") return () => value;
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
            rowsScheme = view.steps.find(step => step.control === "pay_month_dates")?.choices.schemeId;
            starterCountry = view.value.country;
            for (const table of content.querySelectorAll(".cs-leave-table")) table.resizeObserver?.disconnect();
            content.replaceChildren();
            changedControl = changedWords = false;
            const source = view.steps.find(step => step.control === "pay_month_dates")?.choices.paydaySource;
            const prior = find("[data-understood] [data-payday-other]");
            if (prior) {
                prior.previousElementSibling.hidden = false;
                prior.remove();
            }
            if (source) {
                content.append(element("p", source.note, "pbgs-hint"));
                const payday = source.question && find(`[data-understood] [data-answer-id="${source.question}"] dl`);
                if (payday) {
                    const other = element("p", source.other);
                    other.dataset.paydayOther = "true";
                    payday.hidden = true;
                    payday.after(other);
                }
            }
            const companyAnswer = view.company_answer;
            if (view.return_reason) content.append(element("p", view.return_reason, "pbgs-hint pbgs-hint--warn"));
            if (view.note && !view.confirmed) content.append(element("p", view.note, "pbgs-hint"));
            const retained = view.failed_read && !view.steering && !view.confirmed;
            words.value = view.draft_words || (retained ? view.words : "") || "";
            none.textContent = retained ? labels.reviewRequest : labels.none;
            readControl = null;
            allControls = [];
            keep.hidden = !view.editing;
            submit.textContent = view.note ? labels.reviewNote : labels.submit;
            submit.hidden = view.confirmed && !editing;
            change.hidden = view.editing ? !reviewingEdit && !askingPerson : !view.confirmed && !askingPerson && (Boolean(active) || !view.complete);
            none.hidden = askingPerson || (view.confirmed && !editing) || !view.request_option;
            find("[data-pack-words-box]").hidden = (companyAnswer && !askingPerson && !retained) || view.confirmed ||
                (view.complete && !active && !askingPerson && (!view.editing || reviewingEdit));
            if (retained && !askingPerson) {
                const hint = element("p", view.local_only && timeTables.has(view.step?.control)
                    ? labels.tableWords : labels.readFailed, "pbgs-hint pbgs-hint--warn");
                hint.setAttribute("role", "status");
                content.append(hint);
                if (focus) revealMessage(hint);
            }
            const payProblem = view.steps.find(step => step.id === "rows")?.choices?.payProblem;
            if (payProblem && !askingPerson && !view.confirmed) {
                submit.hidden = true;
                const message = element("p", payProblem, "pbgs-hint pbgs-hint--warn");
                message.setAttribute("role", "alert");
                content.append(message);
                if (focus) revealMessage(message);
                // Keep the scheme picker usable if this calendar cannot suggest dates.
                if (view.steps[0].id !== "scheme_id") return;
                active = view.steps[0];
                submit.hidden = false;
            }
            const unavailable = view.steps.some(step => step.control === "overtime_rules" && !step.choices?.sections?.length);
            if (unavailable && !askingPerson) {
                submit.hidden = true;
                change.hidden = true;
                content.append(element("p", labels.rulesUnavailable, "pbgs-hint pbgs-hint--warn"));
                return;
            }
            const suggestions = find("[data-pack-suggestions]");
            suggestions.replaceChildren();
            suggestions.hidden = !view.suggestions?.length;
            if (!suggestions.hidden) {
                suggestions.append(element("h3", labels.documents));
                for (const item of view.suggestions) {
                    lines(item.lines, suggestions);
                    for (const proof of item.proof || []) {
                        suggestions.append(element("small", proof.name), element("blockquote", proof.quote));
                    }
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
                const canApply = !!find("[data-show-apply]");
                const status = heading(canApply ? labels.confirmed : view.status);
                status.className = "cs-pack-status";
                lines(view.lines);
                if (canApply || view.note || view.private_review || view.usual_kept) {
                    if (focus) status.focus();
                    return;
                }
                const flow = element("ol", undefined, "cs-pack-flow");
                for (const text of [labels.confirmed, labels.draft, labels.saved]) flow.append(element("li", text));
                flow.dataset.saved = String(view.saved);
                content.append(flow);
                const details = element("details");
                details.append(element("summary", companyAnswer ? labels.before : labels.see));
                if (view.before_lines?.length) {
                    if (!companyAnswer) details.append(element("h3", labels.before));
                    lines(view.before_lines, details);
                }
                if (!companyAnswer) {
                    details.append(element("h3", view.before_lines?.length ? labels.after : labels.your_answer));
                    lines(view.after_lines, details);
                }
                if (view.before_lines?.length || (!companyAnswer && !["approval_holders", "approval_cover"].includes(view.steps?.[0]?.control))) {
                    content.append(details);
                }
            } else if ((view.company_form || view.setup_form) && (active || view.editing) && !reviewingEdit) {
                const form = element("div", undefined, "cs-pack-fields");
                if (view.setup_form) find(".pbgs-q h1").tabIndex = -1;
                allControls = (view.setup_form ? setupControl : companyControl)(form, view, labels, markControl);
                content.append(form);
                change.hidden = true;
            } else if (view.editing && !reviewingEdit) {
                active = payProblem ? view.steps[0] : view.step || view.steps[0];
                for (const step of view.steps.filter(step => step.row === undefined && !step.choices?.payProblem)) {
                    const section = element("section", undefined, "cs-pack-fields cs-pack-group");
                    if (step.question !== find(".pbgs-q h1").textContent) {
                        const title = element("h2", step.question);
                        title.tabIndex = -1;
                        section.append(title);
                    }
                    if (view.steering && step.id === view.step?.id) {
                        section.append(element("p", labels.steer.replace("%s", () => view.words)));
                        none.hidden = false;
                    } else if (step.current) {
                        section.append(element("p", labels.currentSettings + " · " + step.current, "cs-copy"));
                    } else if (step.hint || !view.time_page) section.append(element("p", step.hint || labels.lead));
                    const read = control(step, section);
                    allControls.push([step, read]);
                    section.addEventListener("focusin", () => { active = step; });
                    section.addEventListener("input", markControl);
                    content.append(section);
                }
            } else {
                const timePage = view.time_page || timeTables.has(view.steps[0]?.control);
                for (const part of reviewingEdit || view.setup_form || (timePage && view.complete && !active) ? [] : view.parts) {
                    if (["approval_holders", "approval_cover"].includes(part.control)) continue;
                    if (part.id === active?.id) continue;
                    const row = element("div", undefined, "cs-pack-part");
                    const info = element("div");
                    info.append(element("strong", part.question));
                    if (part.summary_lines?.length) lines(part.summary_lines, info);
                    else if (!timeTables.has(part.control)) info.append(element("p", describe(part, view.value[part.id])));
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
                    if (!view.setup_form && view.example) content.append(element("p", view.example, "cs-copy"));
                    for (const step of view.steps.filter(step => !view.editing && step.optional && view.value[step.id] === undefined)) {
                        content.append(button(step.question, () => { active = step; editing = true; render(); }));
                    }
                    submit.textContent = view.note ? labels.saveNote : labels.confirm;
                    if (find("[data-start-guided]") && !view.note) submit.hidden = true;
                } else if (active) {
                    const questionHeading = find(".pbgs-q h1");
                    const missingPart = active.question !== questionHeading.textContent;
                    if (missingPart && (view.parts.length || view.words || editing)) {
                        content.append(element("strong", labels.follow, "pbgs-eyebrow"));
                    }
                    if (missingPart) heading(active.question);
                    else questionHeading.tabIndex = -1;
                    const canSteer = view.steering && active.id === view.step?.id &&
                        ["one", "several", "ordered", "leave_table", "leave_starters"].includes(active.control);
                    if (canSteer) {
                        content.append(element("p", labels.steer.replace("%s", () => view.words)));
                        none.hidden = false;
                    } else if (active.current) {
                        content.append(element("p", labels.currentSettings + " · " + active.current, "cs-copy"));
                    } else if (active.hint || !timePage) content.append(element("p", active.hint || labels.lead));
                    const fields = element("div", undefined, "cs-pack-fields");
                    readControl = control(active, fields);
                    fields.addEventListener("input", markControl);
                    content.append(fields);
                }
            }
            if (focus && (!retained || askingPerson)) (content.querySelector("h2") || find(".pbgs-q h1")).focus();
        }
        function markControl(event) {
            if (event?.target?.dataset.box === "scheme_id" && view.editing) {
                const table = content.querySelector('[data-time-step="rows"]');
                if (table) table.hidden = event.target.value !== String(rowsScheme ?? view.value.scheme_id);
            }
            changedControl = true;
            if (words.value && !(view.failed_read && words.value === view.words)) {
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
            if (data.changes?.rows && rowsScheme != null) {
                data = {...data, rows_scheme_id: rowsScheme};
            }
            queue = queue.then(async () => {
                const form = new FormData();
                form.set("action", action);
                form.set("value", JSON.stringify({...data, edit_id: view.edit_id, edit_revision: view.edit_revision, usual_seed: view.usual_seed}));
                saving(true);
                const result = await request("/client-setup/answers/save", form, () => send(action, data, onSuccess));
                if (result) {
                    view = result.pack_view;
                    if (result.start_unchecked === false && labels.confirmAfterCheck) {
                        labels.confirm = labels.confirmAfterCheck;
                    }
                    if (onSuccess) onSuccess();
                }
                saving(changedControl || changedWords, !!result);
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
            const changes = Object.assign({}, ...allControls.map(([step, read]) => stepChanges(step, read())));
            const starter = allControls.some(([step]) => step.control === "leave_starters");
            if (starter && changes.country !== starterCountry) delete changes.keys;
            if ("scheme_id" in changes && String(changes.scheme_id) !== String(rowsScheme ?? view.value.scheme_id)) {
                delete changes.rows;
            }
            return changes;
        }
        let draftFlight = Promise.resolve(true);
        let submitFlight;
        function flush() {
            clearTimeout(draftTimer);
            if (submitFlight) return submitFlight;
            if (busy) return queue;
            draftFlight = draftFlight.then(saveDraft);
            return draftFlight;
        }
        async function saveDraft() {
            if (changedControl && allControls.length && !askingPerson) {
                const changes = readAll();
                changedControl = false;
                if (!words.value) changedWords = false;
                if (!await send("pack_edit_many", {changes})) {
                    changedControl = true;
                    return false;
                }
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
        if (view.routes) return routeTable();
        words.addEventListener("input", () => { if (!askingPerson) { changedWords = true; schedule(); } });
        submit.addEventListener("click", () => {
            if (busy) return;
            clearTimeout(draftTimer);
            // Read the displayed controls now. Only the revision comes from
            // the pending draft. Navigation must wait for this whole operation.
            const payload = captureSubmit();
            root.inert = busy = submit.disabled = true;
            submitFlight = draftFlight.then(() => submitAnswer(payload)).finally(() => {
                root.inert = busy = submit.disabled = false;
                submitFlight = null;
            });
        });
        function captureSubmit() {
            let action, data;
            if (askingPerson) {
                action = "pack_request";
                data = {words: words.value};
            } else if (words.value.trim() && !(view.failed_read && words.value === view.words)) {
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
            let draft;
            if (action === "pack_read") {
                if (allControls.length) draft = ["pack_edit_many", {changes: readAll()}];
                else if (changedControl && active && timeTables.has(active.control) && readControl) {
                    draft = ["pack_edit", {changes: stepChanges(active, readControl())}];
                }
            }
            return {action, data, draft};
        }
        async function submitAnswer({action, data, draft}) {
            changedControl = changedWords = false;
            if (draft && !await send(...draft)) return false;
            return send(action, data, () => {
                root.inert = false;
                afterSubmit();
            });
        }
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
        render();
        if (location.hash === "#cs-edit-answer") {
            history.replaceState(history.state, "", location.pathname + location.search);
            if (view.confirmed) change.click();
        }
        return {flush, startEmpty: () => send("start_empty", {}, afterSubmit)};
    }

    function stepFields(row) {
        const kind = row.querySelector('[data-key="kind"]')?.value;
        if (!kind) return;
        const amount = row.querySelector("[data-money]");
        if (kind === "amount" && amount && !row.querySelector(".cs-money-preview")) {
            const spec = JSON.parse(amount.dataset.money);
            const hint = moneyHint(amount);
            const currency = row.querySelector('[data-key="currency"]');
            if (!currency.value) currency.value = spec.unit;
            const update = () => {
                if (currency.value.trim().toUpperCase() === spec.unit) showMoney(amount, hint, spec, spec, amount.value, true);
                else hint.textContent = "";
            };
            amount.addEventListener("input", update);
            currency.addEventListener("input", update);
            update();
        }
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
        [...row.querySelectorAll('input:not([type="hidden"]),textarea,select,button')].find(el => el.getClientRects().length)?.focus();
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
    function refreshAnswers(markup) {
        const next = new DOMParser().parseFromString(markup, "text/html").body;
        if (!next.matches(".cs-answers") || next.dataset.plan !== page.dataset.plan ||
            next.dataset.reader !== page.dataset.reader || next.dataset.question !== question) {
            throw new Error("Unexpected answer page");
        }
        remember?.();
        lifecycle.abort();
        hints?.disconnect();
        header?.disconnect();
        for (const table of all(".cs-leave-table")) table.resizeObserver?.disconnect();
        page.replaceWith(next);
        mountAnswers();
        return next;
    }
    // Reuse the server's scope, counts, summaries and editor after a keep.
    // No navigation, speculative counters or competing writes from a pending draft.
    let keeping = false;
    const application = find("[data-client-application]");
    application?.addEventListener("change", event => {
        const card = event.target.closest("[data-application]");
        const submit = card?.querySelector("[data-apply-now]");
        if (submit) submit.disabled = !!card.querySelector("input[type=checkbox]:not(:checked)");
    });
    application?.addEventListener("click", async event => {
        const open = event.target.closest("[data-show-apply]");
        if (open) {
            const panel = open.closest("[data-application]").querySelector("[data-apply-panel]");
            panel.hidden = !panel.hidden;
            open.setAttribute("aria-expanded", String(!panel.hidden));
            if (!panel.hidden) panel.querySelector("input, button")?.focus();
            return;
        }
        const submit = event.target.closest("[data-apply-now]");
        if (!submit || submit.disabled || keeping) return;
        const card = submit.closest("[data-application]");
        const password = card.querySelector("[data-apply-password]");
        if (!password.reportValidity()) return;
        keeping = page.inert = true;
        try {
            if (!await saveDetails() || !card.isConnected) return;
            const form = new FormData();
            form.set("csrf_token", csrf);
            form.set("answer", card.dataset.application);
            form.set("password", password.value);
            password.value = "";
            form.set("token", card.dataset.applyToken);
            form.set("question", question);
            form.set("revision", card.dataset.revision);
            form.set("ticks", JSON.stringify(Array.from(card.querySelectorAll("input:checked"), box => box.value)));
            const response = await fetch("/client-setup/answers/apply", {method: "POST", body: form});
            const result = await response.json();
            if (!result.page) return notice(result.error || networkMessage);
            const next = refreshAnswers(result.page);
            const report = next.querySelector("[data-usual-result]");
            report.dataset.applyResult = "";
            report.textContent = result.error || result.message;
            if (!response.ok) report.setAttribute("role", "alert");
            report.hidden = false;
            report.focus();
        } catch {
            notice(networkMessage);
        } finally {
            keeping = page.inert = false;
        }
    });
    async function submitUsual(area, choices, action = "usual_keep") {
        if (keeping) return;
        keeping = true;
        page.inert = true;
        try {
            if (!await saveDetails()) return;
            saving(true);
            const form = new FormData();
            form.set("csrf_token", csrf);
            form.set("question", question);
            form.set("revision", revision);
            form.set("action", action);
            if (action === "usual_restore" && choices[0].id === Number(question) && restore) {
                choices[0].token = restore.dataset.token;
            }
            form.set("value", JSON.stringify({area, choices}));
            const response = await fetch("/client-setup/answers/save", {method: "POST", body: form});
            const result = await response.json();
            if (!response.ok || !result.page) {
                saving(false, false);
                return notice(result.error || networkMessage);
            }
            const next = refreshAnswers(result.page);
            if (result.message) {
                const report = next.querySelector("[data-usual-result]");
                report.textContent = result.message;
                report.hidden = false;
                report.focus();
            } else {
                const controls = next.querySelectorAll("main :is(.cs-answer-editor, .cs-pack) :is(input, select, textarea, button):enabled");
                [...controls].find(field => field.getClientRects().length)?.focus();
            }
        } catch {
            saving(false, false);
            notice(networkMessage, () => submitUsual(area, choices, action));
        } finally {
            page.inert = keeping = false;
        }
    }
    const selection = node => ({id: Number(node.dataset.usualId), token: node.dataset.token});
    const restore = find("[data-usual-restore]");
    restore?.addEventListener("click", () => submitUsual(restore.dataset.area,
        [{id: Number(question), token: restore.dataset.token}], "usual_restore"));
    const ai = find("[data-payai]");
    if (ai) {
        const status = ai.querySelector("[data-ai-status]");
        const drafts = ai.querySelector("[data-ai-drafts]");
        const wait = ai.querySelector("[data-ai-wait]").textContent;
        const message = ai.querySelector('[data-ai-form="ask"] textarea');
        const liveDraft = find(".cs-ongoing textarea[name=text]");
        const words = ai.querySelector("[data-ai-words]");
        const explain = ai.querySelector("[data-ai-explain]");
        const retry = ai.querySelector('[data-ai-action="explain"]');
        function drawDrafts(items) {
            drafts.replaceChildren();
            for (const item of items) {
                const card = ai.querySelector("[data-ai-template]").content.firstElementChild.cloneNode(true);
                card.dataset.item = item.id;
                card.querySelector("[data-ai-preview]").textContent = item.text;
                for (const proof of item.proof) {
                    const label = document.createElement("small");
                    label.textContent = proof.name;
                    const quote = document.createElement("blockquote");
                    quote.textContent = proof.quote;
                    card.querySelector("[data-ai-proof]").append(label, quote);
                }
                drafts.append(card);
            }
        }
        drawDrafts(JSON.parse(drafts.dataset.initial));
        async function ask(action, form, card) {
            const output = action === "explain" && words ? words :
                action === "follow" ? ai.querySelector("[data-ai-reply]") : status;
            const buttons = form ? [...form.querySelectorAll("button")] :
                [...(card || ai).querySelectorAll("[data-ai-action=" + action + "]")];
            if (buttons.some(button => button.disabled)) return;
            buttons.forEach(button => button.disabled = true);
            if (action === "explain" && retry) retry.hidden = true;
            const changesAnswer = ["ask", "close", "use"].includes(action);
            const main = find("main");
            const data = form ? new FormData(form) : new FormData();
            const controller = new AbortController();
            const timeout = setTimeout(() => controller.abort(), 75000);
            try {
                if (changesAnswer || action === "fill") {
                    if (changesAnswer) main.inert = true;
                    if (!await saveDetails() || !ai.isConnected) return;
                }
                const start = revision;
                data.set("action", action);
                data.set("question", question);
                data.set("revision", start);
                data.set("csrf_token", csrf);
                data.set("item", card?.dataset.item || ai.dataset.last || "0");
                if (action === "fill") drafts.classList.add("cs-ai-reading");
                if (action !== "usual") output.textContent = wait;
                const response = await fetch("/client-setup/payai", {method: "POST", body: data, signal: controller.signal});
                const result = await response.json();
                if (!ai.isConnected) return;
                if (result.remaining !== undefined) ai.querySelector("[data-ai-remaining]").textContent = result.remaining;
                if (!response.ok || result.error) {
                    if (action === "explain" && retry) retry.hidden = false;
                    output.textContent = result.error || networkMessage;
                    return;
                }
                if (action === "usual") return;
                output.textContent = result.text || result.message || "";
                if (result.drafts && start === revision) drawDrafts(result.drafts);
                if (action === "drop") card.remove();
                if (result.draft && liveDraft) {
                    liveDraft.value = result.draft;
                    liveDraft.focus();
                }
                if (result.page) {
                    const top = ai.getBoundingClientRect().top;
                    const next = refreshAnswers(result.page);
                    const newCard = next.querySelector("[data-payai]");
                    if (message && action !== "ask" && newCard.querySelector("textarea")) {
                        newCard.querySelector("textarea").value = message.value;
                    }
                    if (liveDraft) next.querySelector(".cs-ongoing textarea[name=text]").value = liveDraft.value;
                    if (action === "use") {
                        next.querySelector("[data-ai-pending]")?.scrollIntoView({block: "nearest"});
                    } else {
                        window.scrollBy(0, newCard.getBoundingClientRect().top - top);
                        newCard.querySelector("[data-ai-team] summary").focus({preventScroll: true});
                    }
                }
            } catch {
                if (action === "explain" && retry) retry.hidden = false;
                output.textContent = networkMessage;
            } finally {
                clearTimeout(timeout);
                if (action === "fill") drafts.classList.remove("cs-ai-reading");
                if (changesAnswer) main.inert = false;
                buttons.forEach(button => button.disabled = false);
            }
        }
        explain.addEventListener("toggle", () => {
            if (!explain.open) return;
            help.detail[question] = help.example[question] = true;
            showHelp();
            if (words && !words.textContent) ask("explain");
        });
        const usual = ai.querySelector("[data-ai-usual]");
        usual.addEventListener("toggle", () => { if (usual.open) ask("usual"); });
        ai.addEventListener("submit", event => {
            event.preventDefault();
            ask(event.target.dataset.aiForm, event.target);
        });
        ai.addEventListener("click", event => {
            const button = event.target.closest("[data-ai-action]");
            if (button) ask(button.dataset.aiAction, null, button.closest("[data-item]"));
        });
        const keep = ai.querySelector("[data-ai-keep]");
        keep?.addEventListener("click", () => submitUsual(keep.dataset.area, [selection(keep)]));
    }
    const offer = find("main > .cs-usual");
    if (offer) {
        find("[data-usual-keep]").addEventListener("click", () => submitUsual(offer.dataset.area, [selection(offer)]));
        find("[data-usual-edit]").addEventListener("click", () => submitUsual(offer.dataset.area, [selection(offer)], "usual_edit"));
    }
    for (const control of all("[data-usual-all]")) control.addEventListener("click", () => {
        find(`[data-usual-topic="${control.dataset.usualAll}"]`).showModal();
    });
    for (const dialog of all("[data-usual-topic]")) {
        dialog.querySelector("[data-usual-cancel]").addEventListener("click", () => dialog.close());
        dialog.querySelector("[data-usual-confirm]").addEventListener("click", () => {
            const choices = Array.from(dialog.querySelectorAll("[data-usual-id]"), selection);
            dialog.close();
            if (questionList.open) questionList.close();
            submitUsual(dialog.dataset.usualTopic, choices);
        });
    }
    find("[data-save-note]")?.addEventListener("click", async () => {
        if (await saveDetails()) location.reload();
    });
    for (const button of all("[data-reply]")) button.addEventListener("click", () => {
        if (packEditor) {
            const row = button.closest("[data-found]");
            const field = row.querySelector("[data-reword]");
            field.value = "";
            field.hidden = false;
            row.querySelector("[data-decision=reword]").hidden = true;
            const submit = row.querySelector("[data-decision=edit]");
            submit.dataset.decision = "reply";
            submit.hidden = false;
            button.hidden = true;
            field.focus();
            return;
        }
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
        const container = row || editor;
        const working = find("[data-working]");
        if (row) row.querySelectorAll("button").forEach(control => control.disabled = true);
        else editor.disabled = true;
        container.setAttribute("aria-busy", "true");
        if (working) working.hidden = false;
        try {
            const response = await fetch(row ? "/client-setup/proposal" : "/client-setup/read", {method: "POST", body: data});
            const result = await response.json();
            if (!result.ok || (result.warning && !result.ids?.length)) return notice(result.error || result.warning || networkMessage);
            history.replaceState(null, "", location.pathname + location.search + (row ? "#cs-found" : "#cs-guide"));
            location.reload();
        } catch {
            notice(networkMessage);
        } finally {
            if (row) row.querySelectorAll("button").forEach(control => control.disabled = false);
            else editor.disabled = false;
            container.removeAttribute("aria-busy");
            if (working) working.hidden = true;
        }
    }
    for (const button of all("[data-decision]")) button.addEventListener("click", () => {
        const row = button.closest("[data-found]");
        if (button.dataset.decision === "reword") {
            const text = row.querySelector("[data-result-text]");
            if (text) text.hidden = true;
            row.querySelector("textarea").hidden = false;
            const primary = row.querySelector("[data-decision=accept], [data-reply]");
            if (primary) primary.hidden = true;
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
    find("[data-start-check]")?.addEventListener("click", async () => {
        // An unchanged table still needs a personal save to check the file.
        if (await save("save", true) && await saveDetails()) location.reload();
    });
    for (const button of all("[data-action]")) button.addEventListener("click", async () => {
        if (!await saveDetails()) return;
        if (button.dataset.action === "start_empty") {
            if (!button.isConnected) return;
            if (packEditor) await packEditor.startEmpty();
            else await save("start_empty");
        } else if (await save(button.dataset.action)) location.reload();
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
            saving(false, !!result);
        };
        pending = pending.then(upload);
    });
}

mountAnswers();
