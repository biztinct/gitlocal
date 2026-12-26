/** @odoo-module **/
/**
 * "Who should decide this step?" — the one drawer that answers it.
 *
 * FIVE WAYS TO FIND A PERSON, and they are genuinely different questions, not
 * five spellings of one:
 *
 *   their manager / their manager's manager  — the request is ABOUT somebody,
 *       so the right approver is worked out from that person's own record.
 *   a responsibility                          — the right approver depends on
 *       WHERE the request comes from, and is named once in People & backups
 *       rather than again in every workflow.
 *   named people                              — a fixed signatory list, which
 *       is what a bank mandate actually is.
 *   one of a team                             — whoever is free first.
 *
 * THE PANEL AT THE BOTTOM IS THE POINT. Every choice above is abstract until
 * it says a NAME, so the drawer runs the step against the example the builder
 * is already showing and prints the people it would really reach — including a
 * backup standing in, and including "nobody, and here is the door that mends
 * it". Choosing without seeing that is how a route gets published that cannot
 * resolve anywhere.
 *
 * NAMING SOMEBODY HERE GRANTS THEM NOTHING. A person who cannot yet open this
 * kind of request is still offered, still choosable, and carries the words
 * "Needs permission" plus what to do about it — because refusing the choice
 * would leave the reader with a puzzle and no way to finish the sentence.
 */
import { Component, onWillStart, useState } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { ic } from "@pb_import_kit/js/import_icons";
import { copy, initials, whoLabel } from "@pb_approval_config/js/sentence";

export class PickerDrawer extends Component {
    static template = "pb_approval_config.PickerDrawer";
    static props = {
        who: { type: Object },
        stepTitle: { type: String, optional: true },
        roles: { type: Array },
        countries: {type: Array}, savedPeople: {type: Array},
        companyId: { type: Number },
        processKey: { type: String, optional: true },
        /** The resolved people for the example, for the preview panel. */
        resolve: { type: Function },
        onSave: { type: Function },
        onClose: { type: Function },
        onAssign: { type: Function, optional: true },
        /** GROUPINGS P3 — present only while groupings are switched on:
         *  [{id, name, phrase, icon, main, live}]. */
        groupings: { type: Array, optional: true },
        onOpenGrouping: { type: Function, optional: true },
    };

    setup() {
        this.ic = ic;
        this.initials = initials;
        this.orm = useService("orm");

        this.state = useState({
            who: copy(this.props.who),
            people: [], knownPeople: {},
            search: "",
            loading: false,
            held: [],
            preview: null,
            // GROUPINGS P3 — "This step would go to", per unit
            unitRows: null,
            unitError: "",
            tryTerm: "",
            tryOptions: [],
            tryId: 0,
            tryPerson: null,
        });

        onWillStart(async () => {
            await this.loadPeople();
            await this.loadHeld();
            if (this.groupingsOn) {
                await this.loadTryOptions();
                await this.loadUnitRows();
            }
            this.refreshPreview();
        });
    }

    // ------------------------------------------------------------ the modes
    get modes() {
        const all = this.allModes;
        // GROUPINGS P3: "Choose by country of work" is this sentence with
        // country of work picked. It is not offered afresh while groupings
        // are on; a step that already uses it keeps it, fully editable.
        if (this.groupingsOn && this.props.who.mode !== "country") {
            return all.filter((md) => md.key !== "country");
        }
        return all;
    }

    get allModes() {
        if (this.groupingsOn) {
            return this.modeList.map((md) => md.key === "role"
                ? { ...md, sub: _t("The right person for each unit.") } : md);
        }
        return this.modeList;
    }

    get modeList() {
        return [
            { key: "country", icon: "globe", title: _t("Choose by country of work"),
              sub: _t("Name an approver for each country. Otherwise, use the manager.") },
            { key: "manager", icon: "user", title: _t("Their manager"),
              sub: _t("Best when the request is about one person.") },
            { key: "skip", icon: "users", title: _t("Their manager's manager"),
              sub: _t("For the bigger asks.") },
            { key: "role", icon: "briefcase",
              title: _t("Somebody's responsibility"),
              sub: _t("Best for whole batches — the right person per part of the business.") },
            { key: "people", icon: "userCheck", title: _t("Named people"),
              sub: _t("A fixed list, such as who may sign at the bank.") },
            { key: "team", icon: "inbox", title: _t("One of a team"),
              sub: _t("Whoever gets to it first decides.") },
        ];
    }

    get role() {
        return this.props.roles.find((r) => r.key === this.state.who.role)
            || this.props.roles[0] || {};
    }

    get chosenIds() {
        return this.state.who.user_ids || [];
    }

    get label() {
        const roles = {};
        for (const role of this.props.roles) { roles[role.key] = role.name; }
        const names = {};
        for (const person of this.state.people) { names[person.id] = person.name; }
        return whoLabel(this.state.who, roles, names, this.groupingPhrases);
    }

    get canSave() {
        const who = this.state.who;
        if (who.mode === "country") {
            const ids = Object.values(who.countries || {});
            return ids.length > 0 && ids.every(Boolean);
        }
        if (who.mode === "people") { return this.chosenIds.length > 0; }
        if (who.mode === "team") { return this.chosenIds.length > 0; }
        if (who.mode === "role" && who.scope === "grouping") {
            return Boolean(who.role) && this.groupingsOn
                && Boolean(this.liveGrouping(who.grouping));
        }
        if (who.mode === "role") { return Boolean(who.role); }
        return true;
    }

    // ------------------------------------------- GROUPINGS P3: by grouping
    get groupingsOn() { return Array.isArray(this.props.groupings); }
    get groupings() { return this.props.groupings || []; }

    get groupingPhrases() {
        const out = {};
        for (const one of this.groupings) { out[one.id] = one.phrase; }
        return out;
    }

    liveGrouping(id) {
        return this.groupings.find((one) => one.id === id && one.live) || null;
    }

    get byGrouping() {
        const who = this.state.who;
        return who.mode === "role" && who.scope === "grouping";
    }

    /** The second select of "[HR lead] [for the person's …]". Each choice
     *  carries its own "for", so a translation can order the words itself. */
    get scopeChoices() {
        const who = this.state.who;
        const out = [{ value: "company", label: _t("for the whole company") }];
        for (const one of this.groupings) {
            if (one.live || (who.scope === "grouping" && who.grouping === one.id)) {
                out.push({ value: `g${one.id}`,
                           label: _t("for the person's %s", one.phrase) });
            }
        }
        // the old "part of the business" lookup is kept for a step that
        // already has it, and never offered afresh
        if (who.scope === "area"
                || (this.props.who.mode === "role" && this.props.who.scope !== "company"
                    && this.props.who.scope !== "grouping")) {
            out.push({ value: "area",
                       label: _t("for its part of the business (as set up before)") });
        }
        return out;
    }

    get scopeChoice() {
        const who = this.state.who;
        if (who.scope === "grouping") { return `g${who.grouping}`; }
        return who.scope === "company" ? "company" : "area";
    }

    async setScopeChoice(ev) {
        const value = ev.target.value;
        const who = this.state.who;
        if (value.startsWith("g")) {
            who.scope = "grouping";
            who.grouping = Number(value.slice(1));
        } else {
            who.scope = value;
            delete who.grouping;
        }
        this.state.tryPerson = null;
        await this.loadUnitRows();
        this.refreshPreview();
    }

    get shownGrouping() {
        return this.groupings.find((one) => one.id === this.state.who.grouping) || null;
    }

    async loadUnitRows() {
        this.state.unitError = "";
        if (!this.groupingsOn || !this.byGrouping || !this.state.who.role) {
            this.state.unitRows = null;
            this.state.tryPerson = null;
            return;
        }
        try {
            const answer = await this.orm.call(
                "pb.approval.matrix", "grouping_step_preview",
                [this.props.companyId, copy(this.state.who), this.state.tryId || false]);
            this.state.unitRows = answer.rows || [];
            this.state.tryPerson = answer.person || null;
        } catch (error) {
            this.state.unitRows = [];
            this.state.tryPerson = null;
            this.state.unitError = (error.data && error.data.message)
                || _t("This could not be worked out.");
        }
    }

    async loadTryOptions() {
        this.state.tryOptions = await this.orm.call(
            "pb.approval.matrix", "grouping_try_options",
            [this.props.companyId, this.state.tryTerm]);
    }

    async onTrySearch(ev) {
        this.state.tryTerm = ev.target.value;
        await this.loadTryOptions();
    }

    async setTryPerson(ev) {
        this.state.tryId = Number(ev.target.value) || 0;
        await this.loadUnitRows();
    }

    unitText(row) {
        if (row.via === "company") {
            return _t("%s — whole-company cover", row.who);
        }
        if (row.via === "gap") { return _t("Nobody — requests would stop"); }
        if (row.via === "empty") { return _t("Nobody works here yet."); }
        return row.who;
    }

    get tryResult() {
        const person = this.state.tryPerson;
        if (!person) { return null; }
        if (person.stops) {
            return { stops: true,
                     text: _t("Nobody is named for %s. The request would stop.", person.name) };
        }
        return { stops: false,
                 text: _t("%(name)s's request goes to %(to)s (%(via)s).",
                          { name: person.name, to: person.to, via: person.via }) };
    }

    openGrouping() {
        if (this.props.onOpenGrouping && this.state.who.grouping) {
            this.props.onOpenGrouping(this.state.who.grouping);
        }
    }

    get filtered() {
        const term = this.state.search.trim().toLowerCase();
        if (!term) { return this.state.people; }
        return this.state.people.filter(
            (person) => person.name.toLowerCase().includes(term)
                || String(person.title || "").toLowerCase().includes(term));
    }

    // -------------------------------------------------------------- reading
    async loadPeople() {
        this.state.loading = true;
        try {
            this.state.people = await this.orm.call(
                "pb.approval.matrix", "user_options",
                [this.state.search, this.state.who.role, this.props.companyId,
                 this.props.processKey || false]);
            for (const person of this.state.people) this.state.knownPeople[person.id] = person;
        } finally {
            this.state.loading = false;
        }
    }

    async loadHeld() {
        if (this.state.who.mode !== "role") { this.state.held = []; return; }
        const grid = await this.orm.call(
            "pb.approval.matrix", "get_people", [this.props.companyId]);
        const row = (grid.roles || []).find(
            (r) => r.key === this.state.who.role);
        this.state.held = row ? row.cells : [];
    }

    refreshPreview() {
        this.state.preview = this.props.resolve(copy(this.state.who));
    }

    // -------------------------------------------------------------- writing
    async setMode(mode) {
        const who = this.state.who;
        who.mode = mode;
        if (mode === "country" && !who.countries) {
            who.countries = {};
            this.addCountry();
        }
        if (mode !== "manager") { delete who.missing_manager; }
        if (mode === "role" && !who.role) {
            who.role = (this.props.roles[0] || {}).key || "";
            // GROUPINGS P3: with groupings on a new role step starts on the
            // whole company; the old "part of the business" is not offered
            who.scope = this.groupingsOn ? "company" : "area";
        }
        if ((mode === "people" || mode === "team") && !who.user_ids) {
            who.user_ids = [];
            who.all = mode === "people";
        }
        if (mode === "team" && !who.label) {
            who.label = _t("The desk");
        }
        if (mode === "role") {
            await this.loadHeld();
            if (this.groupingsOn) { await this.loadUnitRows(); }
        }
        this.refreshPreview();
    }

    get countryRules() { return Object.entries(this.state.who.countries || {}); }

    get availableCountries() {
        return this.props.countries.filter(c => !(c.code in (this.state.who.countries || {})));
    }

    currentCountry(code) {
        return this.props.countries.find(country => country.code === code);
    }

    addCountry() {
        const first = this.availableCountries[0];
        if (first) this.state.who.countries[first.code] = 0;
        this.refreshPreview();
    }

    changeCountry(old, code) {
        const rules = this.state.who.countries;
        if (code === old || !(old in rules) || code in rules) return;
        const uid = rules[old];
        delete rules[old];
        rules[code] = uid;
        this.refreshPreview();
    }

    removeCountry(code) {
        delete this.state.who.countries[code];
        this.refreshPreview();
    }

    setCountryPerson(code, event) {
        this.state.who.countries[code] = Number(event.target.value);
        this.refreshPreview();
    }

    countryPeople(uid) {
        const people = this.state.people.filter(p => p.eligible);
        if (!uid || people.some(p => p.id === uid)) return people;
        const selected = this.props.savedPeople.find(p => p.id === uid)
            || this.state.knownPeople[uid];
        return selected ? [selected, ...people] : people;
    }

    async setRole(ev) {
        this.state.who.role = ev.target.value;
        await this.loadHeld();
        if (this.groupingsOn) { await this.loadUnitRows(); }
        this.refreshPreview();
    }

    setScope(ev) {
        this.state.who.scope = ev.target.value;
        this.refreshPreview();
    }

    setTeamName(ev) {
        this.state.who.label = ev.target.value;
    }

    togglePerson(id) {
        const ids = this.state.who.user_ids || [];
        this.state.who.user_ids = ids.includes(id)
            ? ids.filter((one) => one !== id)
            : ids.concat(id);
        this.refreshPreview();
    }

    setAll(all) {
        this.state.who.all = all;
        this.refreshPreview();
    }

    async onSearch(ev) {
        this.state.search = ev.target.value;
        await this.loadPeople();
    }

    assign(cell) {
        if (this.props.onAssign) {
            this.props.onAssign(this.state.who.role, cell.scope_key);
        }
    }

    save() {
        const who = copy(this.state.who);
        if (who.mode === "country") {
            this.props.onSave({mode: "country", countries: who.countries}, Object.values(this.state.knownPeople));
        } else {
            delete who.countries;
            if (who.mode !== "role" || who.scope !== "grouping") {
                delete who.grouping;
            }
            this.props.onSave(who);
        }
    }
}
