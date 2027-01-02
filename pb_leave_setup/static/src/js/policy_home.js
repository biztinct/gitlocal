/** @odoo-module **/
import { Component, onMounted, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { _t } from "@web/core/l10n/translation";
import { useService } from "@web/core/utils/hooks";
import { gsIcon } from "@pb_guided_studio/js/icons";
import { shortDate, peopleCount, payDecisions } from "./policy_words";

export const MODEL = "pb.leave.policy.studio";
export const HOME = "pb_leave_setup.action_pb_leave_policies";
export const STUDIO = "pb_leave_setup.action_pb_leave_policy_studio";

export class PbLeavePolicies extends Component {
    static template = "pb_leave_setup.PolicyHome";
    static props = {"*":true};
    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = useState({data:null, showEnded:false, failed:false, opening:false, busy:false, review:null, error:false, saved:0, country:"", query:"", ref:"", enable:false, chosen:[]});
        onMounted(() => this.load());
    }
    icon = gsIcon;
    date = shortDate;
    async load() {
        this.state.failed = false;
        try { this.state.data = await this.orm.silent.call(MODEL,"home",[]); }
        catch { this.state.failed = true; }
    }
    get rows() {
        const d = this.state.data;
        return this.state.showEnded ? [...d.policies,...d.ended_policies] : d.policies;
    }
    rowChips(row) {
        const chips = [];
        if (row.status === "live") chips.push(["ok", _t("Live")]);
        if (row.starts) chips.push(["primary",_t("Starts %s",shortDate(row.starts))]);
        if (row.draft_id) chips.push(row.live_id ? ["primary",_t("Change drafted for %s",shortDate(row.draft_from))] : ["muted",_t("Draft")]);
        if (row.undecided) chips.push(["warn",payDecisions(row.undecided)]);
        if (row.ended) chips.push(["muted",_t("Ended %s",shortDate(row.ended))]);
        return chips;
    }
    people(row) { return _t("%(country)s · %(people)s",{country:row.country,people:peopleCount(row.people)}); }
    days(row) { return _t("%s days",row.annual_days); }
    showEnded() { return _t("Show ended (%s)",this.state.data.ended); }
    open(id) { return this.action.doAction(STUDIO,{additionalContext:{pb_lp_edition:id || false}}); }
    kinds() { return this.action.doAction("pb_leave_setup.action_pb_leave_set_up", {additionalContext:{pb_ls_step:"allowance"}}); }
    async review(year, saved = 0) {
        const s = this.state;
        if (s.busy) return;
        this.clearClose();
        s.closeText = "";
        Object.assign(s, {opening:true, busy:true, review:null, planSaved:false, problems:false, error:false, saved, chosen:[], enable:false, ref:"", query:"", country:""});
        try {
            s.review = await this.orm.silent.call(MODEL, "january_review", year ? [year] : []);
            s.plan = { ...s.review.planning };
        } catch { s.error = _t("Could not load the opening. Check your access and try again."); }
        finally { s.busy = false; }
    }
    clearClose() {
        Object.assign(this.state, {closingRows: [], chosenLines: [], closeMessage: "", reason: "", closeError: ""});
    }
    async readClosingFile(ev) {
        const file = ev.target.files[0];
        if (!file) return;
        this.clearClose();
        this.state.closeText = "";
        ev.target.value = "";
        if (file.size > 100000 || !/\.(csv|tsv|txt)$/i.test(file.name)) {
            this.state.closeError = _t("Choose a CSV or text file up to 100 KB.");
            return;
        }
        this.state.busy = true;
        try { this.state.closeText = await file.text(); }
        catch { this.state.closeError = _t("Could not read this file. Paste the rows instead."); }
        finally { this.state.busy = false; }
    }
    get selectedClosing() {
        return this.state.closingRows.filter(r => r.changed && this.state.chosenLines.includes(r.line));
    }
    async checkClosing(save) {
        const s = this.state;
        if (s.busy || !s.closeText.trim()) return;
        const year = s.review.year;
        const args = [year, s.closeText];
        if (save) {
            if (!s.reason.trim() || !this.selectedClosing.length) return;
            args.push(this.selectedClosing, s.reason);
        } else this.clearClose();
        s.closeError = "";
        s.busy = true;
        try {
            const result = await this.orm.silent.call(MODEL, save ? "approve_closing" : "preview_closing", args);
            if (save) {
                s.busy = false;
                await this.review(year);
                s.closeMessage = result === 1
                    ? _t("Closing balance saved. Check the January schedule below.")
                    : _t("Closing balances saved for %s people. Check the January schedule below.", result);
            } else s.closingRows = result;
        } catch (error) {
            s.closeError = error.data?.message || _t("Check the closing balances and try again.");
        } finally { s.busy = false; }
    }
    toggleClosing(line) {
        const s = this.state;
        s.chosenLines = s.chosenLines.includes(line) ? s.chosenLines.filter(x => x !== line) : [...s.chosenLines, line];
    }
    daysText(days) { return String(Number(days.toFixed(4))); }
    async savePlanning() {
        const s = this.state;
        if (s.busy) return;
        s.busy = true;
        s.error = false;
        s.planSaved = false;
        try {
            await this.orm.silent.call(MODEL, "save_planning", [s.review.year, s.plan, s.review.planning]);
            s.busy = false;
            await this.review(s.review.year);
            s.planSaved = !s.error;
        } catch (e) {
            s.error = e.data?.message || _t("Check the dates and try again.");
        } finally {
            s.busy = false;
        }
    }
    get countries() {
        return [...new Set(this.state.review.rows.map(r => r.country))].sort();
    }
    get visible() {
        const s = this.state;
        return s.review.rows.filter(r => (!s.problems || r.needs_review) && (!s.country || r.country === s.country)
            && r.name.toLowerCase().includes(s.query.trim().toLowerCase()));
    }
    get ready() { return this.visible.filter(r => r.ready); }
    get picked() { return this.ready.filter(r => this.state.chosen.includes(r.id)); }
    toggle(id) {
        const a = this.state.chosen;
        this.state.chosen = a.includes(id) ? a.filter(x => x !== id) : [...a, id];
    }
    async authorize() {
        const s = this.state;
        if (s.busy || !this.picked.length || !s.ref.trim() || !(s.review.enabled || s.enable)) return;
        s.busy = true;
        s.error = false;
        s.saved = 0;
        let count;
        try {
            count = await this.orm.silent.call(MODEL, "authorize_january",
                [s.review.year, this.picked, s.ref, s.enable]);
        } catch (e) {
            s.error = e.data?.message || _t("Check the saved list before trying again.");
        } finally { s.busy = false; }
        if (count) await this.review(s.review.year, count);
    }
    get links() {
        return [
            ["action_policy_year_opening",_t("Individual openings")],
            ["action_policy_operations",_t("Grant or check one person")],
            ["action_policy_postings",_t("Balance history")],
            ["action_policy_settlements",_t("Final leave pay-outs")],
        ];
    }
    sibling(id) { return this.action.doAction("pb_timeoff."+id); }
}
registry.category("actions").add("pb_leave_policies",PbLeavePolicies);
