/** @odoo-module **/
/**
 * SETTINGSFLOW P3 — small settings answered right on the Settings step.
 *
 * `INLINE` says which steps answer in place (ledger SF-R11) and how; the
 * component below draws the controls in the middle column and the "Where this
 * shows" picture on the right. The page (`SettingsStudio`) owns the values and
 * the saving, so the rail status, the facts and the Undo stay in one place:
 *
 *   * every change saves the moment it is pressed, through the existing seam
 *     `res.config.settings.pb_save_section` — nothing here writes anything else;
 *   * values are read back with `pb_read_section` (inside the page's one
 *     `step_facts` call), so a value is always what the settings form shows;
 *   * Outgoing email offers "Send a test email to me" (`pb.settings.email_test`)
 *     and, P6 (ledger SF-R18), the company's own sender right here
 *     (`pb.settings.email_sender` / `email_sender_save`, the pop-up's own wizard):
 *     the password is write-only ("Set · Replace") and never comes back.
 *
 * P6 moves Zoho single sign-on, Branding, Demo data and the rest to
 * `settings_inplace.js` (SF-R11 is withdrawn).
 */
import { Component, onMounted, useState } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { user } from "@web/core/user";
import { useService } from "@web/core/utils/hooks";
import { GsChoiceTiles, GsField, GsSwitchRow } from "@pb_guided_studio/js/parts";
import { gsIcon } from "@pb_guided_studio/js/icons";

/** The Pay run review presets; the module's default (30) is the usual choice. */
export const REVIEW_PRESETS = [10, 20, 30, 50, 0];
export const REVIEW_USUAL = 30;

/**
 * ref -> how the step answers in place. `section` is a `SECTIONS` key of
 * `pb_settings/models/native_sections.py` (email has none: it saves nothing).
 * Both refs of a step are listed: the main Settings' category key, and the
 * menu card's ref used when that menu is installed (SF-R1).
 */
export const INLINE = {
    pay_run_review: { section: "pay_run_review", kind: "review" },
    attendance_approvals: { section: "attendance_approvals", kind: "attendance" },
    employee_self_service: { section: "employee_self_service", kind: "ess" },
    "employee_self_service/employee_self_service": { section: "employee_self_service", kind: "ess" },
    ask_hr: { section: "ask_hr", kind: "askhr" },
    "ask_hr/ask_hr": { section: "ask_hr", kind: "askhr" },
    payai_can_act: { section: "payai_can_act", kind: "payai" },
    email: { section: "", kind: "email", more: true },
};

/** The kinds whose facts ARE the controls (the facts card would only repeat them). */
const CONTROLS_ARE_FACTS = ["review", "attendance", "ess", "payai"];
export function factsHidden(spec) { return Boolean(spec && CONTROLS_ARE_FACTS.includes(spec.kind)); }

function pct(values) {
    const n = Number(values && values.pb_review_change_pct);
    return Number.isFinite(n) && n >= 0 ? Math.round(n) : REVIEW_USUAL;
}

/** The rail's status line for an inline step, in words ("30%", "HR team queue"…). */
export function inlineSummary(spec, values) {
    if (!spec || !values) return "";
    switch (spec.kind) {
        case "review": {
            const n = pct(values);
            return n > 0 ? `${n}%` : _t("Off");
        }
        case "attendance":
            return values.pb_timesheet_payroll ? _t("Approved weeks only") : _t("Every recorded hour");
        case "ess": {
            const on = [values.pb_ess_portal_clock && _t("Clock in"), values.pb_me_project_time_enabled && _t("Project time")]
                .filter(Boolean);
            return on.length ? on.join(" · ") : _t("Both off");
        }
        case "askhr":
            return values.pb_ask_hr_owner_id ? values.pb_ask_hr_owner_id.display_name : _t("HR team queue");
        case "payai": {
            const on = [values.payai_tier_look && _t("Look"), values.payai_tier_prepare && _t("Prepare"),
                values.payai_tier_decide && _t("Decide")].filter(Boolean);
            return on.length ? on.join(" · ") : _t("Nothing yet");
        }
    }
    return "";
}

export class SettingsInline extends Component {
    static template = "pb_settings.SettingsInline";
    static components = { GsChoiceTiles, GsField, GsSwitchRow };
    static props = {
        step: Object,
        spec: Object,
        values: { optional: true },          // the section's values, or null while loading
        rows: Array,                          // the step's live facts
        studio: Object,                       // the shell's studio: ask / toast / confirm
        save: Function,                       // (step, changes, field, display?) -> Promise<boolean>
        savedField: { optional: true },       // the control that just saved (its tick)
        error: { optional: true },            // the server's plain message for the last refused save
        place: String,                        // "main" | "side"
        refresh: { type: Function, optional: true },   // P6: read the step's facts again
    };

    setup() {
        this.orm = useService("orm");
        this.icon = gsIcon;
        this.state = useState({ other: "", otherBad: false, named: false, term: "", people: null,
            picking: false, test: null, testing: false, preview: null,
            sender: null, draft: null, senderSaved: null, senderErrors: {}, senderBusy: null });
        onMounted(() => {
            if (this.props.place === "side" && this.props.spec.kind === "review") this.loadPreview();
            if (this.props.place === "main" && this.props.spec.kind === "email") this.loadSender();
        });
    }

    get v() { return this.props.values || {}; }
    get loading() { return !this.props.values; }
    get company() { return user.activeCompany?.name || ""; }
    saved(field) { return this.props.savedField === field; }
    /** Is this field on this database (its module installed)? */
    has(field) { return Object.prototype.hasOwnProperty.call(this.v, field); }
    save(changes, field, display = null) { return this.props.save(this.props.step, changes, field, display); }

    // ------------------------------------------------------------ Pay run review
    get pct() { return pct(this.v); }
    get reviewTiles() {
        const tiles = [
            { value: "10", title: "10%", line: _t("Catches small changes. More payslips to check.") },
            { value: "20", title: "20%", line: _t("Catches most unusual changes.") },
            { value: "30", title: "30%", line: _t("Big changes only.") },
            { value: "50", title: "50%", line: _t("Only very large changes.") },
            { value: "0", title: _t("Off"), line: _t("Only zero pay and holds are marked.") },
        ];
        if (!REVIEW_PRESETS.includes(this.pct)) {
            tiles.push({ value: "own", title: _t("Your own: %s", `${this.pct}%`), line: _t("A limit you typed.") });
        }
        return tiles;
    }
    get reviewValue() { return REVIEW_PRESETS.includes(this.pct) ? String(this.pct) : "own"; }
    pickReview(value) {
        if (value === "own" || value === this.reviewValue) return;
        return this.save({ pb_review_change_pct: Number(value) }, "pb_review_change_pct");
    }
    onOtherInput(ev) {
        this.state.other = ev.target.value;
        this.state.otherBad = false;
    }
    onOtherKey(ev) {
        if (ev.key === "Enter") {
            ev.preventDefault();
            this.commitOther();
        }
    }
    commitOther() {
        const raw = String(this.state.other).trim();
        if (!raw) return;
        if (!/^\d+$/.test(raw)) {
            this.state.otherBad = true;
            return;
        }
        const n = Number(raw);
        this.state.other = "";
        if (n === this.pct) return;
        return this.save({ pb_review_change_pct: n }, "pb_review_change_pct");
    }
    async loadPreview() {
        try {
            await this.props.studio.ask("review_preview", (...a) => this.orm.call(...a),
                ["pb.settings", "review_preview", []], (answer) => { this.state.preview = answer || {}; });
        } catch {
            this.state.preview = {};            // no preview: the chips only
        }
    }
    get reviewCount() {
        const p = this.state.preview;
        if (!p || !p.run) return null;
        const limit = this.pct;
        return p.always + (limit > 0 ? p.changes.filter((c) => c > limit).length : 0);
    }

    // ------------------------------------------------------------ Attendance approvals
    async toggleAttendance(field, on) {
        if (field === "pb_timesheet_block_run" && on) {
            const ok = await this.props.studio.confirm({
                title: _t("Stop pay runs until weeks are approved?"),
                line: _t("A pay run cannot start while any week waits."),
                ok: _t("Turn on"), safe: "cancel",
            });
            if (!ok) return;
        }
        return this.save({ [field]: on }, field);
    }

    // ------------------------------------------------------------ Employee self-service
    toggle(field, on) { return this.save({ [field]: on }, field); }

    // ------------------------------------------------------------ Ask HR
    get owner() { return this.v.pb_ask_hr_owner_id || null; }
    get askTiles() {
        return [
            { value: "queue", title: _t("The HR team queue"), line: _t("Anyone in HR can pick it up") },
            { value: "named", title: _t("One named person"), line: _t("They get every new question first") },
        ];
    }
    get askValue() { return this.owner || this.state.named ? "named" : "queue"; }
    get picking() { return this.askValue === "named" && (!this.owner || this.state.picking); }
    pickAsk(value) {
        if (value === "named") {
            this.state.named = true;
            if (!this.owner) this.state.picking = true;
            return;
        }
        this.state.named = false;
        this.state.picking = false;
        if (this.owner) return this.save({ pb_ask_hr_owner_id: false }, "pb_ask_hr_owner_id");
    }
    onTerm(ev) {
        const term = ev.target.value;
        this.state.term = term;
        if (term.trim().length < 2) {
            this.state.people = null;
            return;
        }
        this.props.studio.ask("askhr_people", (...a) => this.orm.call(...a),
            ["pb.settings", "askhr_people", [term.trim()]], (people) => { this.state.people = people || []; })
            .catch(() => { this.state.people = []; });
    }
    get noPerson() { return _t("Nobody called \"%s\" here.", this.state.term.trim()); }
    async choose(person) {
        this.state.picking = false;
        this.state.term = "";
        this.state.people = null;
        await this.save({ pb_ask_hr_owner_id: person.id }, "pb_ask_hr_owner_id",
            { pb_ask_hr_owner_id: { id: person.id, display_name: person.name } });
    }
    changePerson() { this.state.picking = true; }
    avatar(id) { return `/web/image/res.users/${id}/avatar_128`; }
    get goesTo() {
        return _t("Goes to %s", this.owner ? this.owner.display_name : _t("the HR team queue"));
    }

    // ------------------------------------------------------------ PayAI can act
    get tiers() {
        return [
            { field: "payai_tier_look", label: _t("Look"), line: _t("Open screens and show figures. Changes nothing.") },
            { field: "payai_tier_prepare", label: _t("Prepare"), line: _t("Draft work after the person taps Do it.") },
            { field: "payai_tier_decide", label: _t("Decide"), line: _t("Record an approver's decision once they type it.") },
        ];
    }
    get hasVoice() { return this.has("payai_voice_go_ahead"); }
    async togglePayai(field, on) {
        if (field === "payai_tier_decide" && on) {
            const ok = await this.props.studio.confirm({
                title: _t("Let PayAI decide for people?"),
                line: _t("It can finish tasks without a second check."),
                ok: _t("Turn on"), safe: "cancel",
            });
            if (!ok) return;
        }
        return this.save({ [field]: on }, field);
    }
    get payaiAnswer() {
        if (this.v.payai_tier_decide) return _t("Booked and sent to your manager.");
        if (this.v.payai_tier_prepare) return _t("I have prepared the request. Send it?");
        if (this.v.payai_tier_look) return _t("Here is how many days you have left. Book it from Time.");
        return _t("PayAI will only answer questions.");
    }

    // ------------------------------------------------------------ Outgoing email
    get sender() {
        const row = this.props.rows.find((r) => r.key === "from");
        return row ? row.value : "";
    }
    get testSubject() { return _t("Subject: Test email from %s", this.company); }
    async sendTest() {
        if (this.state.testing) return;
        this.state.testing = true;
        this.state.test = null;
        try {
            await this.props.studio.ask("email_test", (...a) => this.orm.call(...a),
                ["pb.settings", "email_test", []], (answer) => { this.state.test = answer; });
        } catch {
            this.state.test = { ok: false, to: "x", reason: _t("the mail server did not take the email") };
        } finally {
            this.state.testing = false;
        }
    }
    // ------------------------------------------------------------ P6: the sender, in place
    async loadSender() {
        try {
            const sender = await this.orm.call("pb.settings", "email_sender", []);
            this.state.sender = sender;
            if (!sender.exists) this.state.draft = { host: "", port: 465, security: "ssl", user: "", password: "", from: "" };
        } catch {
            this.state.sender = false;          // not theirs to change: the test button only
        }
    }
    get securityOptions() {
        return [{ value: "ssl", label: _t("SSL/TLS") }, { value: "starttls", label: _t("STARTTLS") }];
    }
    senderSaved(key) { return this.state.senderSaved === key; }
    senderError(key) { return this.state.senderErrors[key] || ""; }
    /** One field of an existing sender: saved at once, with Undo (never for the password). */
    async saveSender(key, value) {
        const before = this.state.sender[key];
        const apply = async (v) => { this.state.sender = await this.orm.call("pb.settings", "email_sender_save", [{ [key]: v }]); };
        delete this.state.senderErrors[key];
        this.state.senderBusy = key;
        try {
            await apply(value);
        } catch (error) {
            this.state.senderErrors[key] = (error && error.data && error.data.message) || _t("Not saved. Try again.");
            return false;
        } finally {
            this.state.senderBusy = null;
        }
        this.state.senderSaved = key;
        this.props.studio.later("sender-saved", 2600, () => { this.state.senderSaved = null; });
        const studio = this.props.studio;
        studio.toast(_t("%s changed", this.props.step.title), { kind: "ok",
            action: key === "password" ? undefined : { label: _t("Undo"), icon: "undo", run: async () => {
                try {
                    await apply(before);
                    studio.toast(_t("Changed back"), { kind: "ok" });
                } catch (error) {
                    studio.toast((error && error.data && error.data.message) || _t("Not saved. Try again."), { kind: "error" });
                }
                this.props.refresh?.();
            } } });
        this.props.refresh?.();
        return true;
    }
    async toggleSending(on) {
        if (on) {
            const ok = await this.props.studio.confirm({ title: _t("Send emails through this server?"),
                line: _t("Send a test first if you have not. Emails that fail are listed here."),
                ok: _t("Turn on"), safe: "cancel" });
            if (!ok) return;
        }
        return this.saveSender("on", on);
    }
    onDraft(key, ev) {
        this.state.draft[key] = ev.target.value;
        delete this.state.senderErrors.add;
    }
    get draftReady() {
        const d = this.state.draft;
        return Boolean(d && d.host.trim() && d.user.trim() && d.from.trim() && d.password.trim() && Number(d.port));
    }
    /** A new sender: every field at once. It starts switched off (the wizard's own rule). */
    async addSender() {
        if (!this.draftReady || this.state.senderBusy) return;
        const d = this.state.draft;
        this.state.senderBusy = "add";
        delete this.state.senderErrors.add;
        try {
            this.state.sender = await this.orm.call("pb.settings", "email_sender_save", [{
                host: d.host, port: Number(d.port), security: d.security, user: d.user, password: d.password, from: d.from,
            }]);
            this.state.draft = null;
            this.props.studio.toast(_t("Sender added. Send a test, then switch it on."), { kind: "ok" });
            this.props.refresh?.();
        } catch (error) {
            this.state.senderErrors.add = (error && error.data && error.data.message) || _t("Not saved. Try again.");
        } finally {
            this.state.senderBusy = null;
            if (this.state.draft) this.state.draft.password = "";
        }
    }

    get testWords() {
        const t = this.state.test;
        if (!t) return "";
        if (t.ok) return _t("Sent to %s. Check your inbox.", t.to);
        if (!t.to) return t.reason;
        return _t("Could not send: %s. Open the server settings to fix it.", t.reason);
    }
}
