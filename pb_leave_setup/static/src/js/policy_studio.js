/** @odoo-module **/
import { Component, onMounted, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { router } from "@web/core/browser/router";
import { _t } from "@web/core/l10n/translation";
import { useService } from "@web/core/utils/hooks";
import { GuidedStudio, useGuidedStudio } from "@pb_guided_studio/js/guided_studio";
import { GsChoiceTiles, GsBigNumber, GsChecklist } from "@pb_guided_studio/js/parts";
import { gsIcon } from "@pb_guided_studio/js/icons";
import { MODEL, HOME } from "./policy_home";
import { categoryNames, policySteps, payWord, undecided, shortDate, statusChip,
         joinChoices, carryChoices, exitChoices, workflowChoices, limits, fieldLabels, peopleCount, kindCount, payDecisions } from "./policy_words";

export class PolicyField extends Component {
    static template = "pb_leave_setup.PolicyField";
    static props = ["label", "field", "record", "onChange", "disabled?", "error?", "type?", "options?", "step?", "hint?", "placeholder?", "required?"];
    get value() { return this.props.record[this.props.field] ?? ""; }
    input(ev) {
        const el = ev.target;
        let value = el.value;
        if (this.props.type === "number") value = value === "" ? "" : Number(value);
        if (this.props.type === "checkbox") value = el.checked;
        if (this.props.options) value = this.props.options.find(o => String(o.value) === value)?.value ?? false;
        this.props.onChange(this.props.field,value);
    }
}

export class PbLeavePolicyStudio extends Component {
    static template = "pb_leave_setup.PolicyStudio";
    static props = {"*":true};
    static components = {GuidedStudio, GsChoiceTiles, GsBigNumber, GsChecklist, PolicyField};
    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = useState({data:null,p:{},kinds:[],openKind:"",failed:false,loading:true,err:null});
        this.steps = policySteps();
        this.studio = useGuidedStudio({steps:this.steps, status:key=>this.status(key),backXmlid:HOME,
            inactive:()=>!this.state.data});
        this.id = Number(this.props.action.context?.pb_lp_edition || this.props.state?.edition || router.current.edition);
        onMounted(()=>this.load());
    }
    icon = gsIcon;
    day = shortDate;
    pay = payWord;
    get labels() { return fieldLabels(); }
    get numberProps() { return {label:this.labels.annual_days,value:this.p.annual_days,suffix:_t("days a year"),disabled:this.readonly,onChange:v=>this.change(this.p,"annual_days",v)}; }
    get noLimit() { return _t("0 = no limit"); }
    get carryLabel() { return this.p.carry_basis==="service" ? _t("Days per year of service") : this.labels.carry_cap; }
    get lockLead() { return _t("This policy is live and locked, so past requests keep these rules. To change something, start a new version from a date."); }
    get p() { return this.state.p; }
    get data() { return this.state.data; }
    get hints() {
        return {fulltime:_t("Part-time people are left out until HR confirms them."),never:_t("Days, 0 = never"),
            question:_t("Requests of this kind wait for HR while this is filled in."),proof:_t("For example a certificate."),
            pay:_t("Pay runs count the part the company does not pay as unpaid days."),forty:_t("Up to 40"),
            overtime:_t("Usual answer: off, unless the country’s law sets a cap.")};
    }
    yearLabel(year) { return _t("Year %s",year); }
    get cutoffNote() { return _t("Uses cutoff day %s, set in step 2.",this.p.month_cutoff); }
    get payWarning() { return this.counts === 1 ? _t("1 kind has no pay decision.") : _t("%s kinds have no pay decision.",this.counts); }
    usedBy(k) { return k.used_by?.length ? _t("Used by the kind of leave %s",k.used_by.join(", ")) : _t("Not linked to a kind of leave yet — link it on the Kinds of leave screen"); }
    share(k,key) { return {...this.field({[key]:k[key]*100},key,this.labels[key],{type:"number"}),onChange:(_key,v)=>this.change(k,key,Number(v)/100)}; }
    get readonly() { return true; }
    get cats() { return categoryNames(); }
    get join() { return joinChoices(); }
    get carry() { return carryChoices(); }
    get exit() { return exitChoices(); }
    get flow() { return workflowChoices(); }
    get words() { return limits(); }
    get counts() { return this.state.kinds.filter(undecided).length; }
    get joinWord() { return this.join.find(c=>c.value === this.p.joiner_proration)?.title || _t("Not set"); }
    get crumbs() { return [_t("Time off"),_t("Leave policies"),this.p.name || _t("New policy")]; }
    get backLabel() { return _t("Back to Leave policies"); }
    get chip() { return this.data && statusChip(this.data.status,this.p.effective_from,this.p.effective_to); }
    async load() {
        this.state.loading = true;
        this.state.failed = false;
        try {
            const data = await this.orm.silent.call(MODEL,"load",[this.id]);
            this.accept(data);
            this.props.updateActionState?.({edition:this.id,step:this.studio.state.step});
        } catch { this.state.failed = true; }
        finally { this.state.loading = false; }
    }
    accept(data) {
        this.state.data = data;
        this.state.p = data.edition;
        this.state.kinds = data.kinds;
    }
    get health() {
        const n = this.state.kinds.length;
        const review = [this.p.exit_proration,this.p.joiner_proration].includes("review");
        return [
            {kind:n ? "ok" : "bad",title:n ? kindCount(n) : _t("No kinds of leave yet")},
            {kind:this.counts ? "warn" : "ok",title:this.counts ? payDecisions(this.counts) : _t("Every kind has a pay decision")},
            {kind:review ? "warn" : "ok",title:review ? _t("Some sums are left to HR") : _t("Joiners and leavers are worked out")},
        ];
    }
    status(key) {
        const p=this.p, n=this.state.kinds.length, miss=this.counts;
        const who = p.name && p.country_id && p.effective_from && p.source_reference;
        const lines = {
            who:[p.country && p.effective_from ? _t("%(country)s, from %(date)s",{country:p.country,date:shortDate(p.effective_from)}) : _t("Country and start date"), Boolean(who)],
            yearly:[_t("%(days)s days · %(rule)s",{days:p.annual_days,rule:this.joinWord}), p.annual_days > 0],
            unused:[p.carry_basis === "service" ? _t("%s days per year of service",p.carry_cap) : _t("Up to %s days carried",p.carry_cap), !p.opening_cap || p.opening_cap>=p.annual_days],
            exit:[_t("Paid up to %s days",p.exit_cashout_cap),p.exit_divisor>0],
            kinds:[!n ? _t("None yet") : miss ? _t("%(kinds)s · %(decisions)s",{kinds:kindCount(n),decisions:payDecisions(miss)}) : (n===1 ? _t("1 kind, all decided") : _t("%s kinds, all decided",n)), Boolean(n && !miss)],
            overtime:[p.overtime_policy_enabled ? _t("%(m)s h a month · %(y)s h a year",{m:p.overtime_monthly_limit,y:p.overtime_annual_limit}) : _t("Off"), !p.overtime_policy_enabled || (p.overtime_monthly_limit>0 && p.overtime_monthly_limit<=40 && (p.overtime_annual_limit===200 || (p.overtime_annual_limit===300 && p.overtime_extended_limit_authority)))],
            request:[p.workflow_mode==="portal" ? _t("In Payobook") : _t("Email and leave form"),p.workflow_mode!=="portal" || p.workflow_authority_ref],
            check:[this.health.filter(row=>row.kind!=="ok").length ? _t("%s things to look at",this.health.filter(row=>row.kind!=="ok").length) : _t("Everything is ready"),true],
        };
        const [value,ok]=lines[key];
        let state = ok ? "done" : "warn";
        if (key==="check" || (key==="unused" && ok && !this.readonly && !this.studio.state.seen[key])) state="todo";
        return {state,text:value};
    }
    get facts() {
        const p=this.p;
        return [[_t("Starts"),shortDate(p.effective_from)],[_t("Covers"),p.full_time_only ? _t("%s, full-time",peopleCount(this.data.people)) : peopleCount(this.data.people)],
            [_t("Yearly leave"),_t("%s days",p.annual_days)],[_t("New joiner"),this.joinWord],
            [_t("Carried over"),this.status("unused").text],[_t("On leaving"),this.status("exit").text]];
    }
    get kindsSorted() { return [...this.state.kinds].sort((a,b)=>Number(undecided(b))-Number(undecided(a))); }
    undecided = undecided;
    amount(k) {
        if (k.category==="annual") return _t("%s days a year, set in step 2",this.p.annual_days);
        if (!k.quantity) return _t("No limit");
        return _t("%(amount)s %(unit)s · %(period)s",{amount:k.quantity,unit:this.words[k.counting],period:this.words[k.limit_period]});
    }
    countryOpts(rows) { return rows.map(r=>({value:r.id,label:r.name})); }
    opts(values) { return values.map(value=>({value,label:this.words[value] || String(value)})); }
    limitsByYear() { return this.data.limits_by_year; }
    toggleKind(k) { this.state.openKind=this.state.openKind===k.category ? "" : k.category; }
    field(record,field,label,extra={}) {
        return {record,field,label,disabled:this.readonly,onChange:(key,value)=>this.change(record,key,value),...extra};
    }
    choice(field,options,usual) {
        return {options,usual,value:this.p[field],disabled:this.readonly,onChange:value=>this.change(this.p,field,value)};
    }
    change() {}
}
registry.category("actions").add("pb_leave_policy_studio",PbLeavePolicyStudio);
