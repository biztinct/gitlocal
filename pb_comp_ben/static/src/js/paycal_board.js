/** @odoo-module **/
/**
 * `pb_comp_ben_paycal` — the Payroll calendar lens on the Pay Run hub.
 *
 * THE HERO IS THE COUNTDOWN. Every other lens on this hub answers "what is in
 * front of me"; this one answers "how long have I got", which is the question
 * an officer actually has on a Tuesday. So the biggest thing on the screen is a
 * number of days, and the year strip underneath is the context for it.
 *
 * THE SWITCH SAYS WHICH WAY IT IS SET (R54). Reminders ship OFF, and a screen
 * that does not say so is a screen somebody reports as broken. The banner says
 * it, with the number the nightly job would have sent.
 *
 * R1 — OWL reserves `lt`/`gt`/`lte`/`gte`/`and`/`or`/`not`/`in` as operators, so
 * no `t-as` variable here is named any of those; the month loop is `mo`.
 * R2 — JavaScript has no implicit string concatenation; every sentence in this
 * file is one expression.
 */
import { Component, useState, useRef, useEffect, onWillStart, onWillDestroy } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { ic } from "@pb_import_kit/js/import_icons";

export class PbPaycalBoard extends Component {
    static template = "pb_comp_ben.PbPaycalBoard";
    static props = ["*"];

    // Words the template picks between in an expression; a literal there is
    // never extracted for translation (LEARN REFRESH step 6).
    get L() {
        return {
            switchOff: _t("Switch off"), switchOn: _t("Switch on"),
            closed: _t("Closed"), open: _t("Open"),
        };
    }

    setup() {
        this.orm = useService("orm");
        this.notif = useService("notification");
        this.action = useService("action");

        this.state = useState({
            loaded: false,
            allowed: true,
            why: "",
            canWrite: false,
            remindersOn: false,
            year: new Date().getFullYear(),
            years: [],
            months: [],
            next: null,
            kpis: {},

            open: null,          // the month whose panel is open
            // Reopening a closed month needs a reason — it is the only
            // account anybody reviewing the payroll will have of why.
            reopenReason: "",
            setting: null,
            preview: null,
            previewLoading: false,
            previewError: false,
            error: "",
            invalid: "",
            building: false,     // the "build the year" dialog
            buildDays: null,
            build: {},
            busy: false,
        });

        this.builder = useRef("builder");
        this.previewId = 0;
        onWillDestroy(() => this.cancelPreview());
        useEffect(() => {
            if (!this.builder.el) { return; }
            const previous = document.activeElement;
            this.builder.el.querySelector(".pcal-in").focus();
            return () => previous?.focus();
        }, () => [this.state.building]);
        useEffect(() => {
            if (this.state.error && this.builder.el) {
                const target = this.builder.el.querySelector('[aria-invalid="true"]')
                    || this.builder.el.querySelector('[role="alert"]');
                target?.focus();
                target?.scrollIntoView({ block: "nearest" });
            }
        }, () => [this.state.error, this.state.invalid]);
        onWillStart(async () => { await this.load(); });
    }

    ic(n, s = 16) { return ic(n, s); }

    async load(year) {
        try {
            const data = await this.orm.call("pb.paycal", "get_board",
                                             [year || this.state.year]);
            Object.assign(this.state, {
                allowed: data.allowed,
                why: data.why || "",
                canWrite: data.can_write,
                canBuild: data.can_build,
                buildDays: data.build_days,
                setting: data.payday_setting,
                remindersOn: data.reminders_on,
                year: data.year || this.state.year,
                years: data.years || [],
                months: data.months || [],
                next: data.next || null,
                kpis: data.kpis || {},
            });
        } catch (e) {
            console.warn("pb_comp_ben: the payroll calendar could not be read", e);
            this.state.allowed = false;
            this.state.why = _t("The payroll calendar could not be read just now.");
        } finally {
            this.state.loaded = true;
        }
    }

    async refresh() { await this.load(this.state.year); }

    async pickYear(year) {
        this.state.open = null;
        await this.load(year);
    }

    get nextYear() {
        return Number(this.state.next?.month?.slice(0, 4));
    }

    get showNextYearLabel() {
        return _t("Show months in %s", this.nextYear);
    }

    get calendarYears() {
        const years = new Set([...this.state.years, this.state.year]);
        if (this.nextYear) years.add(this.nextYear);
        return [...years].sort((a, b) => a - b);
    }

    // ------------------------------------------------------- the numbers
    /** One quiet line; none of these figures filters anything. */
    get glance() {
        const k = this.state.kpis || {};
        const ahead = { key: "ahead", n: k.ahead || 0, label: _t("still ahead"), tone: "", run: null };
        if (!this.hasMonths && this.state.next) return [ahead];
        return [
            { key: "planned", n: k.planned || 0, label: _t("months planned"), tone: "", run: null },
            ahead,
            { key: "closed", n: k.closed || 0, label: _t("closed"), tone: "", run: null },
            { key: "reminders", n: k.reminders || 0, label: _t("reminders sent"), tone: "", run: null },
        ];
    }

    // ------------------------------------------------------------- the hero
    /** The countdown sentence, built as ONE expression (R34). */
    get countdown() {
        const n = this.state.next;
        if (!n) { return _t("Nothing is planned ahead — build the year to see a countdown here."); }
        const d = n.days_left;
        if (d === 0) { return _t("Changes close today."); }
        if (d === 1) { return _t("Changes close tomorrow."); }
        return _t("%s days until changes close for %s.", d, n.label);
    }

    get hasMonths() { return (this.state.months || []).length > 0; }

    // ------------------------------------------------------------ the panel
    toggleMonth(mo) {
        this.state.open = (this.state.open && this.state.open.id === mo.id)
            ? null : mo;
    }

    isOpen(mo) { return !!(this.state.open && this.state.open.id === mo.id); }

    async setState(mo, next) {
        if (!this.state.canWrite) { return; }
        this.state.busy = true;
        try {
            const r = await this.orm.call("pb.paycal", "set_state",
                                          [mo.id, next, this.state.reopenReason || ""]);
            await this.load(this.state.year);
            this.state.reopenReason = "";
            // REOPENING A MONTH IS A DECISION; CLOSING ONE IS NOT. Where a
            // route is published the press becomes a request, and the month
            // is still closed until somebody agrees.
            if (r && r.pending) {
                this.notif.add(r.message || _t("Sent for approval."),
                               { type: "info" });
            } else {
                this.notif.add(next === "closed"
                    ? _t("This month is closed to changes.")
                    : _t("This month is open again."), { type: "success" });
            }
        } catch (e) {
            this.notif.add(e.message ? e.message.data ? e.message.data.message
                : e.message : _t("That could not be saved."), { type: "danger" });
        } finally {
            this.state.busy = false;
        }
    }

    // ------------------------------------------------------- build the year
    get savedChoice() {
        const setting = this.state.setting;
        return setting.choices.find(([key]) => key === setting.value)?.[1];
    }

    get policyChanged() {
        return this.state.build.policy !== this.state.setting.value;
    }

    openBuild() {
        if (!this.state.canWrite || this.state.busy) { return; }
        this.state.build = { ...this.state.buildDays, months: 12, offsets: "5,2,0", policy: this.state.setting.value };
        this.state.error = this.state.invalid = "";
        this.state.preview = null;
        this.state.building = true;
        this.updatePreview(false);
    }

    onBuildKey(ev) {
        if (ev.key === "Escape") { this.closeBuild(); }
        if (ev.key !== "Tab") { return; }
        const buttons = this.builder.el.querySelectorAll("button:enabled");
        const first = buttons[0];
        const last = buttons[buttons.length - 1];
        if (ev.shiftKey && ev.target === first || !ev.shiftKey && ev.target === last) {
            ev.preventDefault();
            (ev.shiftKey ? last : first).focus();
        }
    }

    closeBuild() {
        if (this.state.busy) { return; }
        this.cancelPreview();
        this.state.building = false;
    }

    cancelPreview() {
        clearTimeout(this.previewTimer);
        this.previewId++;
    }

    invalidDay() {
        return ["cutoff", "pay"].find(key => {
            const day = Number(this.state.build[key]);
            return !Number.isInteger(day) || day < 1 || day > 28;
        });
    }

    updatePreview(edited) {
        this.cancelPreview();
        const request = this.previewId;
        this.state.previewError = false;
        this.state.previewLoading = !this.invalidDay();
        if (!this.state.previewLoading) { return; }
        const args = [Number(this.state.build.cutoff), Number(this.state.build.pay)];
        this.previewTimer = setTimeout(async () => {
            try {
                const result = await this.orm.call("pb.paycal", "payday_examples", args);
                if (request === this.previewId) { this.state.preview = result; }
            } catch {
                if (request === this.previewId) { this.state.previewError = true; }
            } finally {
                if (request === this.previewId) { this.state.previewLoading = false; }
            }
        }, edited ? 220 : 0);
    }

    onBuildField(field, ev) {
        this.state.build[field] = ev.target.value;
        this.state.error = this.state.invalid = "";
        if (field === "cutoff" || field === "pay") { this.updatePreview(true); }
    }

    async saveSetting() {
        if (this.state.busy || !this.state.canWrite || !this.policyChanged) { return; }
        this.state.busy = true;
        this.state.error = this.state.invalid = "";
        try {
            this.state.setting = await this.orm.call("pb.paycal", "save_payday_setting",
                [this.state.build.policy, this.state.setting.company_id]);
            this.notif.add(_t("Payday setting saved. No months were changed."), { type: "success" });
        } catch (error) {
            this.state.invalid = "policy";
            this.state.error = error.data?.message || _t("The payday setting could not be saved.");
        } finally {
            this.state.busy = false;
        }
    }

    async confirmBuild() {
        if (this.state.busy || !this.state.canBuild) { return; }
        const b = this.state.build;
        this.state.invalid = this.invalidDay() || "";
        if (this.state.invalid) {
            this.state.error = this.state.invalid === "cutoff" ? _t("Enter a closing day from 1 to 28.")
                : _t("Enter a payday from 1 to 28.");
            return;
        }
        if (!Number.isInteger(Number(b.months)) || Number(b.months) < 1 || Number(b.months) > 24) {
            this.state.invalid = "months";
            this.state.error = _t("Enter a number of months from 1 to 24.");
            return;
        }
        this.state.busy = true;
        this.state.error = "";
        try {
            const res = await this.orm.call("pb.paycal", "build_year", [
                Number(b.cutoff), Number(b.pay), false, Number(b.months), b.offsets,
                b.policy, this.state.setting.company_id,
            ]);
            this.cancelPreview();
            this.state.building = false;
            await this.load(this.state.year);
            const made = res.created || 0;
            const skipped = res.skipped || 0;
            this.notif.add(
                made === 1
                    ? _t("1 month added. %s were already there.", skipped)
                    : _t("%s months added. %s were already there.", made, skipped),
                { type: "success" });
        } catch (e) {
            this.state.error = e.data?.message || _t("The year could not be built.");
        } finally {
            this.state.busy = false;
        }
    }

    // -------------------------------------------------------- the reminders
    async toggleReminders() {
        this.state.busy = true;
        try {
            const on = await this.orm.call("pb.paycal", "set_reminders",
                                           [!this.state.remindersOn]);
            this.state.remindersOn = on;
            this.notif.add(on
                ? _t("Reminders are on. People will be emailed before each closing date.")
                : _t("Reminders are off. Nothing will be emailed."),
                { type: "success" });
        } finally {
            this.state.busy = false;
        }
    }

    async runReminders() {
        this.state.busy = true;
        try {
            const res = await this.orm.call("pb.paycal", "run_reminders_now", []);
            await this.load(this.state.year);
            // R46 — no bracketed plurals anywhere a person reads.
            let msg;
            if (!res.enabled) {
                msg = _t("Reminders are switched off. %s would have gone out today.",
                         res.would);
            } else if (res.sent === 1) {
                msg = _t("1 reminder went out.");
            } else {
                msg = _t("%s reminders went out.", res.sent);
            }
            this.notif.add(msg, { type: "info" });
        } catch (e) {
            this.notif.add(_t("That could not be run just now."), { type: "danger" });
        } finally {
            this.state.busy = false;
        }
    }

    openAll() { this.action.doAction("pb_comp_ben.action_pb_payroll_calendar"); }
}

registry.category("actions").add("pb_comp_ben_paycal", PbPaycalBoard);
