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
        this.state = useState({data:null, showEnded:false, failed:false});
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
    // LEAVEUNIFY: the way back is Leave set-up, on "Rules and requests", where each policy's
    // way of asking and any stuck request sit
    kinds() { return this.action.doAction("pb_leave_setup.action_pb_leave_set_up", {additionalContext:{pb_ls_step:"rules"}}); }
    get links() {
        return [
            ["action_policy_year_opening",_t("Year opening")],
            ["action_policy_operations",_t("Grant or check one person")],
            ["action_policy_postings",_t("Balance history")],
            ["action_policy_settlements",_t("Final leave pay-outs")],
        ];
    }
    sibling(id) { return this.action.doAction("pb_timeoff."+id); }
}
registry.category("actions").add("pb_leave_policies",PbLeavePolicies);
