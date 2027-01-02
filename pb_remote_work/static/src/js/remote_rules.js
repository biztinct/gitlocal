/** @odoo-module **/
/**
 * PORTAL3 P4 — "Remote work rules" (Settings › HR). ONE page per country, the
 * single-page guided layout of Overtime rules: the answers in the middle, in
 * the owner's order (who it is for, allowance, abroad, who approves, office
 * days), and on the side "What staff will see" and a try-it example.
 *
 * The try-it and the office-day list come from the server
 * (`pb.remote.hr.rules_preview`), which runs the SAME rule check the
 * employee's send runs, on the unsaved answers, writing nothing.
 *
 * Changes are kept on the page until "Save changes"; "Saved" shows after,
 * and leaving with unsaved changes asks first. Pressing the browser's Back
 * button and choosing to stay puts this page's address back (the browser has
 * already moved it). "Stop using these rules" with unsaved changes says they
 * will be lost. Save, start and stop send the edit number the screen loaded,
 * so a screen older than somebody else's change is told to reload.
 */
import { Component, onMounted, onPatched, onWillStart, onWillUnmount, useRef, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { browser } from "@web/core/browser/browser";
import { router } from "@web/core/browser/router";
import { _t } from "@web/core/l10n/translation";
import { useSetupAction } from "@web/search/action_hook";
import { GsField, GsSwitchRow, GsExample } from "@pb_guided_studio/js/parts";
import { gsIcon } from "@pb_guided_studio/js/icons";

const MODEL = "pb.remote.hr";
const copy = (value) => JSON.parse(JSON.stringify(value));

/** One person (or login, or job title) box: type to find, pick, remove. */
export class RrPicker extends Component {
    static template = "pb_remote_work.RrPicker";
    static props = ["label", "kind", "policyId", "value", "onChange", "multi?", "line?", "disabled?", "showLogin?"];
    icon = gsIcon;
    setup() {
        this.orm = useService("orm");
        this.state = useState({ query: "", results: [], open: false, busy: false });
        this.seq = 0;
        onWillUnmount(() => clearTimeout(this.timer));
    }
    get chosen() {
        const v = this.props.value;
        return this.props.multi ? (v || []) : (v ? [v] : []);
    }
    onInput(ev) {
        this.state.query = ev.target.value;
        clearTimeout(this.timer);
        this.timer = setTimeout(() => this.search(), 250);
    }
    async search() {
        const token = ++this.seq;
        this.state.busy = true;
        try {
            const rows = await this.orm.call(MODEL, "rules_people",
                [this.props.policyId, this.state.query, this.props.kind]);
            if (token === this.seq) {
                const have = new Set(this.chosen.map((p) => p.id));
                this.state.results = rows.filter((r) => !have.has(r.id));
                this.state.open = true;
            }
        } finally {
            if (token === this.seq) this.state.busy = false;
        }
    }
    onFocus() { if (!this.state.open) this.search(); }
    onKey(ev) { if (ev.key === "Escape") { this.state.open = false; } }
    pick(row) {
        this.props.onChange(this.props.multi ? [...this.chosen, row] : row);
        this.state.query = "";
        this.state.open = false;
    }
    remove(row) {
        this.props.onChange(this.props.multi ? this.chosen.filter((p) => p.id !== row.id) : false);
    }
    get loginWords() { return { yes: _t("Has a login"), no: _t("No login") }; }
    removeLabel(p) { return _t("Remove %s", p.name); }
}

export class RemoteRules extends Component {
    static template = "pb_remote_work.RemoteRules";
    static components = { GsField, GsSwitchRow, GsExample, RrPicker };
    static props = ["*"];
    icon = gsIcon;

    setup() {
        this.orm = useService("orm");
        this.notification = useService("notification");
        this.state = useState({
            loading: true, error: "", overview: null, policyId: null, data: null,
            values: null, dirty: false, busy: false, saved: false, saveError: "",
            adding: false, add: { company_id: "", country_id: "", home_city: "" },
            preview: null, previewBusy: false, previewError: "",
            sample: { employee: false, place_kind: "country", country_id: "", city: "", tz: "",
                      date_from: "", date_to: "" },
        });
        this.alive = true;
        this.seq = 0;
        // the floating helper button sits in the bottom right corner, over the
        // side panel: the panel always ends above it, wherever the page is
        // scrolled (before the panel sticks its top is lower, so a fixed
        // height cannot do it)
        this.root = useRef("root");
        this.fit = () => {
            cancelAnimationFrame(this.fitFrame);
            this.fitFrame = requestAnimationFrame(() => this.fitAside());
        };
        onMounted(() => {
            window.addEventListener("scroll", this.fit, true);
            window.addEventListener("resize", this.fit);
            this.fit();
        });
        onPatched(() => this.fit());
        this.unload = (ev) => { if (this.state.dirty) { ev.preventDefault(); ev.returnValue = ""; } };
        window.addEventListener("beforeunload", this.unload);
        useSetupAction({ beforeLeave: () => this.leaveOk() });
        onWillStart(() => this.start());
        onWillUnmount(() => {
            this.alive = false;
            clearTimeout(this.timer);
            window.removeEventListener("beforeunload", this.unload);
            window.removeEventListener("scroll", this.fit, true);
            window.removeEventListener("resize", this.fit);
            cancelAnimationFrame(this.fitFrame);
        });
    }

    /** Room kept under the side panel for the floating helper button. */
    fitAside() {
        const aside = this.root.el?.querySelector(".pbrr-layout > aside");
        if (!aside) return;
        if (getComputedStyle(aside).position !== "sticky") {
            aside.style.removeProperty("max-height");
            return;
        }
        const top = Math.max(aside.getBoundingClientRect().top, 0);
        aside.style.maxHeight = `${Math.max(240, Math.floor(window.innerHeight - top - 112))}px`;
    }

    message(e) { return e?.data?.message || _t("That did not work. Check your connection and try again."); }

    leaveOk() {
        if (!this.state.dirty) return true;
        const leave = window.confirm(_t("You have changes that are not saved. Leave without saving them?"));
        if (!leave) this.keepAddress();
        return leave;
    }

    /** Remember where this page is the moment the first unsaved change is made. */
    markDirty() {
        if (!this.state.dirty) {
            this.home = { url: browser.location.href, state: copy(router.current) };
        }
        this.state.dirty = true;
        this.state.saved = false;
    }

    /** The person chose to stay: if Back already moved the address, put ours back. */
    keepAddress() {
        const home = this.home;
        if (home && browser.location.href !== home.url) {
            router.pushState(home.state, { replace: true, sync: true });
        }
    }

    // ------------------------------------------------------------ loading
    async start() {
        this.state.loading = true;
        try {
            const overview = await this.orm.call(MODEL, "rules_overview", []);
            this.state.overview = overview;
            this.state.add.company_id = String(overview.company_id || overview.companies[0]?.id || "");
            const first = overview.rules[0];
            if (first) {
                await this.open(first.id, true);
            } else {
                this.state.adding = true;
            }
            this.state.error = "";
        } catch (e) {
            this.state.error = this.message(e);
        } finally {
            this.state.loading = false;
        }
    }

    async open(policyId, force = false) {
        if (!force && !this.leaveOk()) return;
        const data = await this.orm.call(MODEL, "rules_load", [policyId]);
        if (!this.alive) return;
        this.take(data);
        this.state.adding = false;
        this.state.saved = false;
        this.state.saveError = "";
        this.state.sample = { employee: false, place_kind: "country", country_id: "", city: "", tz: "",
                              date_from: this.plusDays(data.today, 14), date_to: this.plusDays(data.today, 18) };
        this.refresh(true);
    }

    take(data) {
        this.state.data = data;
        this.state.policyId = data.values.id;
        this.state.values = copy(data.values);
        this.state.dirty = false;
    }

    plusDays(iso, n) {
        if (!iso) return "";
        const d = new Date(`${iso}T12:00:00Z`);
        d.setUTCDate(d.getUTCDate() + n);
        return d.toISOString().slice(0, 10);
    }

    get rulesList() { return this.state.overview?.rules || []; }
    get v() { return this.state.values; }
    get companyOptions() { return (this.state.overview?.companies || []).map((c) => ({ value: String(c.id), label: c.name })); }
    get countryOptions() {
        return [{ value: "", label: _t("Choose a country") },
            ...(this.state.overview?.countries || []).map((c) => ({ value: String(c.id), label: c.name }))];
    }
    get abroadCountryOptions() {
        const home = this.v?.country.id;
        return [{ value: "", label: _t("Choose a country") },
            ...(this.state.overview?.countries || []).filter((c) => c.id !== home)
                .map((c) => ({ value: String(c.id), label: c.name }))];
    }
    get tzOptions() { return this.state.data?.tz_choices || []; }
    /** The select of "How often" works on text values (templates have no `String`). */
    get officeLocations() {
        return [{ value: "", label: _t("All work locations") }, ...(this.state.data?.locations || [])];
    }
    get everyWeeks() { return String(this.v?.office_every_weeks || 1); }
    get weeksOptions() {
        return [1, 2, 3, 4].map((n) => ({ value: String(n),
            label: n === 1 ? _t("Every week") : _t("Every %s weeks", n) }));
    }

    // ------------------------------------------------------------- editing
    change(key, value) {
        if (this.state.busy) return false;
        this.markDirty();
        this.v[key] = value;
        this.refresh();
        return true;
    }
    num(key, value) { return this.change(key, Number(value)); }

    addArrangement() {
        this.markDirty();
        this.v.arrangements = [...this.v.arrangements, { id: false, employee: false, note: "", date_to: "" }];
    }
    setArrangement(row, key, value) {
        this.markDirty();
        row[key] = value;
        if (key === "employee" || key === "date_to") this.refresh();
    }
    removeArrangement(index) {
        this.markDirty();
        this.v.arrangements = this.v.arrangements.filter((_, i) => i !== index);
        this.refresh();
    }

    /** The answers in the shape the server takes. */
    payload() {
        const v = this.v;
        const id = (p) => (p ? p.id : false);
        return {
            home_city: v.home_city, home_city_aliases: v.home_city_aliases, home_tz: v.home_tz,
            days_per_year: v.days_per_year, requests_per_year: v.requests_per_year,
            days_per_request: v.days_per_request, max_time_difference: v.max_time_difference,
            allow_abroad: v.allow_abroad, equipment_rule: v.equipment_rule,
            country_head: id(v.country_head), ceo: id(v.ceo), standin: id(v.standin),
            leadership: v.leadership.map(id), hr_users: v.hr_users.map(id),
            office_days_on: v.office_days_on, office_first_date: v.office_first_date || false,
            office_every_weeks: v.office_every_weeks,
            office_location: v.office_location || "",
            office_jobs: v.office_jobs.map(id),
            arrangements: v.arrangements.filter((r) => r.employee).map((r) => ({
                employee_id: r.employee.id, note: r.note || "", date_to: r.date_to || false })),
        };
    }

    async save() {
        if (this.state.busy) return;
        if (this.v.arrangements.some((r) => !r.employee)) {
            this.state.saveError = _t("Choose a person on every line of the remote arrangements, or remove the empty line.");
            return;
        }
        this.state.busy = true;
        this.state.saveError = "";
        try {
            const data = await this.orm.call(MODEL, "rules_save",
                [this.state.policyId, this.payload(), this.state.data.values.revision]);
            this.take(data);
            this.state.saved = true;
            await this.reloadOverview();
            this.refresh(true);
        } catch (e) {
            this.state.saveError = this.message(e);
        } finally {
            this.state.busy = false;
        }
    }

    async startUsing() {
        if (this.state.dirty) await this.save();
        if (this.state.dirty || this.state.saveError) return;
        this.state.busy = true;
        try {
            const data = await this.orm.call(MODEL, "rules_start",
                [this.state.policyId, this.state.data.values.revision]);
            this.take(data);
            await this.reloadOverview();
            this.notification.add(_t("These rules are in use. Staff they cover now see Remote work."), { type: "success" });
        } catch (e) {
            this.state.saveError = this.message(e);
        } finally {
            this.state.busy = false;
        }
    }

    async stopUsing() {
        const words = this.state.dirty
            ? _t("Stop using these rules? Your changes that are not saved will be lost. Staff will no longer see Remote work. Requests already sent stay as they are.")
            : _t("Stop using these rules? Staff will no longer see Remote work. Requests already sent stay as they are.");
        if (!window.confirm(words)) return;
        this.state.busy = true;
        try {
            const data = await this.orm.call(MODEL, "rules_stop",
                [this.state.policyId, this.state.data.values.revision]);
            this.take(data);
            await this.reloadOverview();
            this.notification.add(_t("These rules are no longer in use."), { type: "info" });
        } catch (e) {
            this.state.saveError = this.message(e);
        } finally {
            this.state.busy = false;
        }
    }

    async reloadOverview() {
        this.state.overview = await this.orm.call(MODEL, "rules_overview", []);
    }

    // -------------------------------------------------------- new country
    showAdd() {
        if (!this.leaveOk()) return;
        this.state.dirty = false;
        this.state.adding = true;
        this.state.add.country_id = "";
        this.state.add.home_city = "";
        this.state.saveError = "";
    }
    cancelAdd() {
        this.state.adding = false;
        this.state.saveError = "";
    }
    async create() {
        const a = this.state.add;
        this.state.busy = true;
        this.state.saveError = "";
        try {
            const data = await this.orm.call(MODEL, "rules_create",
                [Number(a.company_id) || false, Number(a.country_id) || false, a.home_city]);
            await this.reloadOverview();
            this.state.busy = false;
            await this.open(data.values.id, true);
        } catch (e) {
            this.state.saveError = this.message(e);
        } finally {
            this.state.busy = false;
        }
    }

    // ------------------------------------------------------------ try it
    setSample(key, value) {
        this.state.sample[key] = value;
        if (key === "place_kind" || key === "country_id") this.state.sample.tz = "";
        this.refresh();
    }

    refresh(now = false) {
        clearTimeout(this.timer);
        this.timer = setTimeout(() => this.preview(), now ? 0 : 350);
    }

    async preview() {
        if (!this.state.policyId || !this.v) return;
        const token = ++this.seq;
        this.state.previewBusy = true;
        try {
            const s = this.state.sample;
            const result = await this.orm.call(MODEL, "rules_preview", [this.state.policyId, this.payload(), {
                employee_id: s.employee ? s.employee.id : false, place_kind: s.place_kind,
                country_id: s.place_kind === "abroad" ? (Number(s.country_id) || false) : false,
                city: s.city, tz: s.tz, date_from: s.date_from, date_to: s.date_to }]);
            if (this.alive && token === this.seq) {
                this.state.preview = result;
                this.state.previewError = "";
            }
        } catch (e) {
            if (this.alive && token === this.seq) this.state.previewError = this.message(e);
        } finally {
            if (this.alive && token === this.seq) this.state.previewBusy = false;
        }
    }

    get tryResult() { return this.state.preview?.try || null; }
    get verdictWords() {
        const t = this.tryResult;
        if (!t) return "";
        return { allowed: _t("Allowed"), not_allowed: _t("Not allowed"),
                 incomplete: _t("Not finished yet"), not_covered: _t("Not covered") }[t.verdict] || "";
    }
    get sampleTz() { return this.tryResult?.tz_choices || []; }

    // ------------------------------------------------- what staff will see
    hoursWords(h) {
        const minutes = Math.round(Number(h || 0) * 60);
        const hh = Math.floor(minutes / 60), mm = minutes % 60;
        if (!minutes) return _t("no time difference");
        if (hh && mm) return _t("%(h)s h %(m)s min", { h: hh, m: mm });
        return hh ? (hh === 1 ? _t("1 hour") : _t("%s hours", hh)) : _t("%s minutes", mm);
    }
    get staffLines() {
        const v = this.v;
        if (!v) return [];
        const country = v.country.name, city = v.home_city || _t("the home city");
        const lines = [
            _t("Working from home in %s is normal and needs no request.", city),
            _t("Each year: working days, up to %(days)s; requests, up to %(reqs)s. It starts again on 1 January.",
               { days: v.days_per_year, reqs: v.requests_per_year }),
            _t("Working days in one request: at most %s.", v.days_per_request),
            _t("They can ask for: in %(country)s, outside %(city)s.", { country, city }),
            v.allow_abroad
                ? _t("They can ask for: outside %(country)s, at most %(hours)s away.", { country, hours: this.hoursWords(v.max_time_difference) })
                : _t("They cannot ask to work outside %s.", country),
            _t("Their manager decides first, then the country head. The CEO decides alone for the Leadership Team and for people who report to the CEO."),
        ];
        if (v.allow_abroad && v.equipment_rule) {
            lines.push(_t("Taking company equipment abroad needs its own approval."));
        }
        lines.push(_t("They pay their own travel and remote work costs."));
        return lines;
    }
    get statusWords() {
        if (this.state.dirty) return _t("Changes not saved");
        if (this.v?.in_use) return _t("In use");
        return _t("Not in use yet");
    }
    get blockers() { return (this.state.data?.problems || []).filter((p) => p.kind === "block"); }
    get warnings() { return (this.state.data?.problems || []).filter((p) => p.kind === "warn"); }
    get whoLine() {
        return _t("People in %(company)s whose country of work is %(country)s: %(n)s today.",
                  { company: this.v.company.name, country: this.v.country.name, n: this.state.data.staff });
    }
    get placeOptions() {
        const country = this.v.country.name;
        return [{ value: "country", label: _t("In %s, outside the home city", country) },
                { value: "abroad", label: _t("Outside %s", country) }];
    }
    stepName(s) { return s.ready ? s.name : _t("%s · cannot approve yet", s.name); }
    skippedWords(o) { return _t("Skipped: %s", o.holiday); }
    get ceoNeedsStandin() { return this.v?.ceo && !this.v.ceo.login; }
}

registry.category("actions").add("pb_remote_rules", RemoteRules);
registry.category("pb_settings_embed").add("remote_rules", { Component: RemoteRules });
