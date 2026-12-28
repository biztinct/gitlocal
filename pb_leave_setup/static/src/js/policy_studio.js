/** @odoo-module **/
import { Component, onMounted, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { router } from "@web/core/browser/router";
import { _t } from "@web/core/l10n/translation";
import { useService } from "@web/core/utils/hooks";
import { GuidedStudio, useGuidedStudio } from "@pb_guided_studio/js/guided_studio";
import { GsChoiceTiles, GsBigNumber, GsChecklist, GsDone } from "@pb_guided_studio/js/parts";
import { gsIcon } from "@pb_guided_studio/js/icons";
import { PolicyExample } from "./policy_example";
import { MODEL, HOME } from "./policy_home";
import { categoryNames, policySteps, payWord, undecided, shortDate, statusChip,
         joinChoices, carryChoices, exitChoices, workflowChoices, limits, fieldLabels, peopleCount, kindCount, payDecisions } from "./policy_words";

export class PolicyField extends Component {
    static template = "pb_leave_setup.PolicyField";
    static props = ["label", "field", "record", "onChange", "disabled?", "error?", "type?", "options?", "step?", "hint?", "placeholder?", "required?", "info?"];
    setup() { this.help = useState({open:false}); }
    icon = gsIcon;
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
    static components = {PolicyExample, GuidedStudio, GsChoiceTiles, GsBigNumber, GsChecklist, GsDone, PolicyField};
    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = useState({id:false,data:null,p:{},kinds:[],openKind:"",failed:false,loading:true,err:null,dirty:false,band:"",checks:[],done:null,checkFailed:false,working:false,endDate:"",changeDate:"",changeError:"",changeOpen:false});
        this.steps = policySteps();
        this.pendingSave = {revision:0, promise:null};
        const route = router.current;
        this.suggestedName = route.policy_name || new URL(window.location.href).searchParams.get("policy_name");
        const action = this.props.action;
        const sameAction = [action.id, action.xml_id, action.path].some(key=>key && String(key)===String(route.action));
        this.startStep = this.props.state?.step || action.context?.pb_lp_step || (sameAction && route.step);
        if (!this.steps.some(s=>s.key===this.startStep)) this.startStep = null;
        this.studio = useGuidedStudio({steps:this.steps, status:key=>this.status(key),backXmlid:HOME,
            locked:key=>!this.id && key!=="who", onLeaveStep:()=>this.save(), primary:()=>this.primary(),
            beforeLeave:()=>this.beforeLeave(), dirty:()=>this.state.dirty && !!this.id, inactive:()=>!this.state.data || this.state.changeOpen || this.state.done});
        this.id = Number(this.props.state?.edition ?? router.current.edition ?? this.props.action.context?.pb_lp_edition) || false;
        onMounted(()=>this.load());
    }
    get id() { return this.state.id; }
    set id(value) { this.state.id=value; }
    icon = gsIcon;
    day = shortDate;
    pay = payWord;
    get labels() { return fieldLabels(); }
    get numberProps() { return {label:this.labels.annual_days,value:this.p.annual_days,suffix:_t("days a year"),error:this.state.err?.field==="annual_days" ? this.state.err.message : false,disabled:this.readonly,onChange:v=>this.change(this.p,"annual_days",v)}; }
    get noLimit() { return _t("0 = no limit"); }
    get carryLabel() { return this.p.carry_basis==="service" ? _t("Days per year of service") : this.labels.carry_cap; }
    get lockLead() { return _t("This policy is live and locked, so past requests keep these rules. To change something, start a new version from a date."); }
    get p() { return this.state.p; }
    get data() { return this.state.data; }
    get hints() {
        return {fulltime:_t("Part-time people are left out until HR confirms them."),never:_t("Days, 0 = never"),
            question:_t("Requests of this kind wait for HR while this is filled in."),proof:_t("For example a certificate."),
            pay:_t("Pay runs count the part the company does not pay as unpaid days."),forty:_t("Up to 40"),
            overtime:_t("Usual answer: off, unless the country’s law sets a cap."),overtimeProof:_t("Pay runs then need the approval and the monthly timesheet for overtime hours.")};
    }
    yearLabel(year) { return _t("Year %s",year); }
    get cutoffNote() { return _t("Uses cutoff day %s, set in step 2.",this.p.month_cutoff); }
    get payWarning() { return this.counts === 1 ? _t("1 kind has no pay decision.") : _t("%s kinds have no pay decision.",this.counts); }
    usedBy(k) { return k.used_by?.length ? _t("Used by the kind of leave %s",k.used_by.join(", ")) : _t("Not linked to a kind of leave yet — link it on the Kinds of leave screen"); }
    share(k,key) { return {...this.field({[key]:k[key]*100},key,this.labels[key],{type:"number"}),onChange:(_key,v)=>this.change(k,key,Math.max(0,Math.min(100,Number(v)))/100)}; }
    get storageKey() {
        return this.data ? "pb_lp_new:"+this.data.context_company_id+":"+this.data.user_id : "";
    }
    rememberNew(clear=false) {
        if (!this.storageKey) return;
        try {
            if (clear) sessionStorage.removeItem(this.storageKey);
            else if (!this.id) sessionStorage.setItem(this.storageKey,JSON.stringify(this.p));
        } catch { /* Storage may be disabled. */ }
    }
    get whoReady() {
        const p = this.p;
        return Boolean(String(p.name || "").trim() && String(p.source_reference || "").trim() && p.country_id && p.effective_from);
    }
    get readonly() { return this.data?.readonly ?? true; }
    restoreNew() {
        try {
            const kept = JSON.parse(sessionStorage.getItem(this.storageKey) || "null");
            if (kept && typeof kept === "object") {
                for (const key of ["name","source_reference","source_effective_date","country_id","company_id","effective_from","full_time_only"]) {
                    if (Object.hasOwn(kept,key)) this.p[key] = kept[key];
                }
                this.locationNames();
                this.state.dirty = true;
            }
        } catch { /* Invalid or unavailable session storage. */ }
    }
    locationNames() {
        const country = this.data.countries.find(c=>c.id===this.p.country_id);
        this.p.country = country?.name || "";
        this.p.country_code = country?.code || "";
        this.p.company = this.data.companies.find(c=>c.id===this.p.company_id)?.name || "";
    }
    markDirty() {
        this.pendingSave.revision++;
        this.state.dirty = true;
        this.state.err = null;
        const retry = this.studio.state.saved === "failed";
        this.studio.state.saved = "unsaved";
        this.rememberNew();
        if (retry) this.studio.later("save",250,()=>this.save());
    }
    change(record,key,value) {
        if (this.readonly) return;
        if (["annual_days","carry_cap","opening_cap","exit_divisor","exit_cashout_cap","quantity","max_request_days","medical_after_days","month_cutoff","overtime_monthly_limit","notice_from_days"].includes(key)) {
            value = value === "" ? "" : Number(value);
        }
        record[key] = value;
        if (key === "country_id" || key === "company_id") this.locationNames();
        if (key === "pay_treatment") {
            if (value === "unpaid") record.pay_funding = "none";
            else if (value === "unconfigured") record.pay_funding = "unconfigured";
            else if (!["employer","external","mixed"].includes(record.pay_funding)) record.pay_funding = "employer";
            if (value === "paid") record.paid_fraction = 1;
            if (value === "unpaid") record.paid_fraction = 0;
        }
        if (["annual_days","carry_basis","carry_cap","opening_cap"].includes(key)) {
            this.studio.later("limits",100,()=>this.refreshLimits());
        }
        this.markDirty();
    }
    get availableKinds() {
        const used = new Set(this.state.kinds.map(k=>k.category));
        return Object.entries(this.cats).filter(([key])=>!used.has(key));
    }
    addKind(key) {
        if (this.readonly || this.state.kinds.some(k=>k.category===key)) return;
        this.state.kinds.push({category:key,quantity:0,counting:"working",limit_period:"event",max_request_days:0,
            medical_after_days:0,event_evidence_required:false,review_reason:"",source_pages:"",
            pay_treatment:"unconfigured",pay_funding:"unconfigured",paid_fraction:1,employer_paid_fraction:0,used_by:[]});
        this.state.openKind = key;
        this.markDirty();
    }
    removeKind(key) {
        if (this.readonly || key === "annual") return;
        this.state.kinds = this.state.kinds.filter(k=>k.category!==key);
        this.state.openKind = "";
        this.markDirty();
    }
    async primary() {
        if (this.studio.state.moving || this.state.loading) return;
        if (!this.id && (!this.whoReady || !await this.save())) return;
        if (this.studio.index < this.steps.length-1) return this.studio.next();
        if (!this.readonly) return this.publish();
    }
    save() {
        if (!this.pendingSave.promise) this.pendingSave.promise=this.saveEdits().finally(()=>{this.pendingSave.promise=null;});
        return this.pendingSave.promise;
    }
    validate() {
        const p=this.p;
        const fail=(step,field,message)=>({ok:false,step,field,message});
        if (!String(p.name || "").trim()) return fail(1,"name",_t("Give this policy a name."));
        if (!p.country_id) return fail(1,"country_id",_t("Choose a country."));
        if (!p.effective_from) return fail(1,"effective_from",_t("Choose a start date."));
        if (!String(p.source_reference || "").trim()) return fail(1,"source_reference",_t("Name the written policy this follows."));
        if (this.data.base && p.effective_from<=this.data.today) return fail(1,"effective_from",_t("Choose a start date after today."));
        for (const [step,key] of [[2,"annual_days"],[3,"carry_cap"],[4,"exit_cashout_cap"],[4,"exit_divisor"]]) {
            if (p[key]<0 || (key==="exit_divisor" && !(p[key]>0))) {
                return fail(step,key,_t("Days cannot be below zero, and a day of pay needs a number above zero."));
            }
        }
        if (p.opening_cap && p.opening_cap<p.annual_days) return fail(3,"opening_cap",_t("The start-of-year limit must be at least the yearly days. Use 0 for no limit."));
        if ([p.joiner_proration,p.exit_proration].includes("half_month") && !(Number.isInteger(p.month_cutoff) && p.month_cutoff>=1 && p.month_cutoff<=27)) {
            return fail(2,"month_cutoff",_t("Pick a cutoff day from 1 to 27."));
        }
        for (const k of this.state.kinds) {
            for (const key of ["quantity","medical_after_days","max_request_days","paid_fraction","employer_paid_fraction"]) {
                if (k[key]<0 || (key.endsWith("fraction") && k[key]>1)) {
                    this.state.openKind=k.category;
                    return fail(5,key,_t("Days cannot be below zero and a share is between 0 and 100%."));
                }
            }
            if (k.pay_funding==="mixed" && k.pay_treatment==="partial" && k.employer_paid_fraction>k.paid_fraction) {
                this.state.openKind=k.category;
                return fail(5,"employer_paid_fraction",_t("The company's share cannot exceed the share of pay kept."));
            }
        }
        if (p.overtime_policy_enabled) {
            if (!(p.overtime_monthly_limit>0 && p.overtime_monthly_limit<=40 && [200,300].includes(p.overtime_annual_limit))) {
                return fail(6,"overtime_monthly_limit",_t("Overtime: up to 40 hours a month, and 200 or 300 a year."));
            }
            if (p.overtime_annual_limit===300 && !String(p.overtime_extended_limit_authority || "").trim()) {
                return fail(6,"overtime_extended_limit_authority",_t("Say who allowed 300 overtime hours."));
            }
        }
        if (p.workflow_mode==="portal" && !String(p.workflow_authority_ref || "").trim()) {
            return fail(7,"workflow_authority_ref",_t("Say who agreed to drop the email and form."));
        }
        if (!(Number(p.notice_from_days)>=0) || p.notice_from_days==="") {
            return fail(7,"notice_from_days",_t("Use 0 or more days. 0 = never."));
        }
        return null;
    }
    async saveEdits() {
        while (this.state.dirty && !this.readonly) {
            if (!this.whoReady && !this.id) return false;
            const revision = this.pendingSave.revision;
            this.studio.state.saved = "saving";
            let result=this.validate();
            try {
                if (!result) {
                    const vals = JSON.parse(JSON.stringify(this.p));
                    vals._stamp = this.data.stamp;
                    result = await this.orm.silent.call(MODEL,"save",[this.id || false,vals,JSON.parse(JSON.stringify(this.state.kinds))]);
                }
            } catch (e) {
                this.studio.state.saved = "failed";
                if (e.data?.name?.endsWith("AccessError")) this.studio.toast(_t("Only an HR manager or a leave administrator can change leave policies."));
                return false;
            }
            if (result.ok === false) {
                if (result.locked) {
                    this.state.dirty = false;
                    await this.load();
                    this.state.band = _t("This policy has just gone live. It is locked now.");
                    return false;
                }
                this.state.err = result;
                this.studio.state.saved = "unsaved";
                this.studio.select(this.steps[(result.step || 1)-1].key);
                return false;
            }
            this.rememberNew(true);
            this.id = result.edition.id;
            this.props.updateActionState?.({edition:this.id});
            if (result.changed_by) this.state.band = _t("Changed by %s a moment ago",result.changed_by);
            if (revision === this.pendingSave.revision) {
                this.accept(result);
                this.state.dirty = false;
            } else {
                this.state.data = result;
                this.p.id = this.id;
            }
        }
        this.studio.state.saved = this.id ? "saved" : "unsaved";
        return true;
    }
    async beforeLeave() {
        if (!this.state.dirty || await this.save()) return true;
        if (!await this.studio.confirm(_t("Leave without saving?"),_t("Your latest changes have not been saved."),_t("Leave screen"))) return false;
        this.rememberNew(true);
        this.state.dirty = false;
        return true;
    }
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
            const data = await this.orm.silent.call(MODEL,this.id ? "load" : "blank",this.id ? [this.id] : []);
            this.accept(data);
            if (!this.id) {
                if (this.suggestedName) {
                    this.p.name = this.suggestedName;
                }
                this.restoreNew();
                this.studio.state.saved = "unsaved";
                this.studio.select("who");
            } else if (!data.readonly && !this.startStep) {
                const missing = this.steps.find(s=>s.key!=="check" && this.status(s.key).state === "warn");
                this.studio.select(missing?.key || "check");
            } else if (this.startStep) {
                this.studio.select(this.startStep);
            }
            this.props.updateActionState?.({edition:this.id,step:this.studio.state.step});
        } catch { this.state.failed = true; }
        finally { this.state.loading = false; }
    }
    accept(data) {
        this.state.data = data;
        this.state.p = data.edition;
        this.state.kinds = data.kinds;
        this.state.checks = data.checks || [];
        this.state.endDate = data.edition.effective_to || "";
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
        const issues = this.state.checks.filter(row=>row.kind!=="ok").length;
        const lines = {
            who:[p.country && p.effective_from ? _t("%(country)s, from %(date)s",{country:p.country,date:shortDate(p.effective_from)}) : _t("Country and start date"), Boolean(who)],
            yearly:[_t("%(days)s days · %(rule)s",{days:p.annual_days,rule:this.joinWord}), p.annual_days > 0],
            unused:[p.carry_basis === "service" ? _t("%s days per year of service",p.carry_cap) : _t("Up to %s days carried",p.carry_cap), !p.opening_cap || p.opening_cap>=p.annual_days],
            exit:[_t("Paid up to %s days",p.exit_cashout_cap),p.exit_divisor>0],
            kinds:[!n ? _t("None yet") : miss ? _t("%(kinds)s · %(decisions)s",{kinds:kindCount(n),decisions:payDecisions(miss)}) : (n===1 ? _t("1 kind, all decided") : _t("%s kinds, all decided",n)), Boolean(n && !miss)],
            overtime:[p.overtime_policy_enabled ? _t("%(m)s h a month · %(y)s h a year",{m:p.overtime_monthly_limit,y:p.overtime_annual_limit}) : _t("Off"), !p.overtime_policy_enabled || (p.overtime_monthly_limit>0 && p.overtime_monthly_limit<=40 && (p.overtime_annual_limit===200 || (p.overtime_annual_limit===300 && p.overtime_extended_limit_authority)))],
            request:[p.workflow_mode==="portal" ? _t("In Payobook") : _t("Email and leave form"),p.workflow_mode!=="portal" || p.workflow_authority_ref],
            check:[issues ? (issues === 1 ? _t("1 thing to look at") : _t("%s things to look at",issues)) : _t("Everything is ready"),true],
        };
        let [value,ok]=lines[key];
        let state = ok ? "done" : "warn";
        if (key==="check" || (key==="unused" && ok && !this.readonly && !this.studio.state.seen[key])) state="todo";
        if (key==="who" && !who && !this.studio.state.seen.who) state="todo";
        if (!this.id) {
            // Nothing is done before step 1 is saved: no ticks, 0 of 8.
            if (key!=="who" || state==="done") state="todo";
            if (key==="check") value=_t("Finish step 1 first");
        }
        if (this.state.err?.step === this.steps.findIndex(s=>s.key===key)+1) state="warn";
        return {state,text:value};
    }

    async checkPolicy() {
        if (!this.id) return;
        try {
            await this.studio.ask("checks",id=>this.orm.silent.call(MODEL,"checks",[id]),[this.id],
                rows=>{this.state.checks=rows;this.state.checkFailed=false;});
        } catch { this.state.checkFailed=true; }
    }
    get checkRows() {
        return this.state.checks.map(r=>({...r,jump:!this.readonly && r.step ? _t("Go to step %s",r.step) : false}));
    }
    get blocked() { return this.state.checkFailed || !this.state.checks.length || this.state.checks.some(r=>r.kind==="bad"); }
    jump(n) { return this.studio.go(this.steps[n-1].key); }
    get lifecycleAction() {
        if (!this.data?.can_manage || this.data.status!=="live") return false;
        if (this.data.draft_id) return {label:_t("Open the draft"),icon:"pencil",onClick:()=>this.moveTo(this.data.draft_id)};
        return {label:_t("Change from a date"),icon:"pencil",onClick:()=>this.showChange()};
    }
    async moveTo(id,step) {
        this.state.done=null;
        this.state.err=null;
        this.state.checks=[];
        this.state.dirty=false;
        this.state.openKind="";
        this.state.band="";
        this.studio.state.seen={};
        this.studio.state.saved="saved";
        this.id=id;
        this.props.updateActionState?.({edition:id,step:step || "who"});
        await this.load();
        if (!this.state.failed) {
            const missing=this.steps.find(s=>s.key!=="check" && this.status(s.key).state==="warn");
            this.studio.select(step || (this.readonly ? "who" : missing?.key || "check"));
        }
    }
    showChange() {
        const start=luxon.DateTime.fromISO(this.data.today).plus({months:1}).startOf("month");
        this.state.changeDate=start.toISODate();
        this.state.changeError="";
        this.state.changeOpen=true;
        requestAnimationFrame(()=>document.querySelector('.pbgs-dlg [name="change_date"]')?.focus());
    }
    changeKeys(event) {
        if (event.key==="Escape") { event.preventDefault();this.state.changeOpen=false; }
        if (event.key!=="Tab") return;
        const items=[...event.currentTarget.querySelectorAll("input,button:enabled")];
        if (event.shiftKey && document.activeElement===items[0]) {
            event.preventDefault();items.at(-1)?.focus();
        } else if (!event.shiftKey && document.activeElement===items.at(-1)) {
            event.preventDefault();items[0]?.focus();
        }
    }
    async startChange() {
        if (!this.state.changeDate || this.state.changeDate<=this.data.today || this.state.changeDate<=this.p.effective_from) {
            this.state.changeError=_t("Choose a start date after today.");
            return;
        }
        const result=await this.lifecycle("start_change",[this.id,this.state.changeDate]);
        if (!result) return;
        if (!result.ok) { this.state.changeError=result.message; return; }
        this.state.changeOpen=false;
        await this.moveTo(result.id,"yearly");
    }
    async lifecycle(method,args) {
        if (this.state.working) return null;
        this.state.working=true;
        try { return await this.orm.silent.call(MODEL,method,args); }
        catch (error) {
            this.studio.toast(error.data?.name?.endsWith("AccessError") ? _t("Only an HR manager or a leave administrator can change leave policies.") :
                _t("That could not be saved. Check your answers and try again."));
            return null;
        } finally {this.state.working=false;}
    }
    async setEnd() {
        const reply=await this.lifecycle("set_end",[this.id,this.state.endDate]);
        if (!reply) return;
        if (reply.ok===false) {this.state.err=reply;return;}
        this.state.err=null;
        this.accept(reply);
        this.studio.toast(_t("End date saved."));
    }
    async publish() {
        if (this.blocked || this.readonly || this.state.working || !await this.save()) return;
        const result=await this.lifecycle("publish",[this.id]);
        if (!result) return;
        if (!result.ok) {
            if (result.checks) this.state.checks=result.checks;
            else if (result.locked) {
                await this.load();
                this.state.band=_t("This policy has just gone live. It is locked now.");
            } else {
                this.state.err=result;
                if (result.step) this.studio.select(this.steps[result.step-1].key);
            }
            return;
        }
        this.state.done=result;
    }
    async deleteDraft() {
        const line=this.data.base ? _t("The live policy is not touched.") : _t("This cannot be undone.");
        if (!await this.studio.confirm(_t("Delete this draft?"),line,_t("Delete this draft"))) return;
        const reply=await this.lifecycle("delete_draft",[this.id]);
        if (reply?.ok) { this.state.dirty=false;return this.studio.exit(); }
        if (reply) this.studio.toast(reply.message);
    }
    get doneProps() {
        const d=this.state.done;
        const title=d.starts>this.data.today ? _t("%(name)s goes live on %(date)s",{name:d.name,date:shortDate(d.starts)}) : _t("%s is live",d.name);
        const people=d.people===1 ? _t("1 person is covered.") : _t("%s people are covered.",d.people);
        const line=d.prev_end ? _t("Today's policy ends on %(date)s. %(people)s",{date:shortDate(d.prev_end),people}) : people;
        return {title,line,backLabel:this.backLabel,openLabel:_t("Open the policy"),onBack:()=>this.studio.exit(),onOpen:()=>this.moveTo(d.id,"who")};
    }
    get publishFrom() { return _t("It applies to leave starting on or after %s.",shortDate(this.p.effective_from)); }
    get previousEnds() { return _t("Today's policy ends on %s.",shortDate(this.data.prev_end)); }
    get changes() {
        const base=this.data.base;
        if (!base) return [];
        const result=[];
        const choices={joiner_proration:this.join,exit_proration:this.exit,carry_basis:this.carry,workflow_mode:this.flow};
        const display=(key,val)=>{
            if (choices[key]) return choices[key].find(x=>x.value===val)?.title || _t("Not set");
            if (["paid_fraction","employer_paid_fraction"].includes(key)) return _t("%s%%",Math.round(val*100));
            if (["overtime_policy_enabled","event_evidence_required","round_exit_days"].includes(key)) return val ? _t("On") : _t("Off");
            return this.words[val] || (val==null || val===false || val==="" ? _t("Not set") : String(val));
        };
        const label={...this.labels,round_exit_days:_t("Round earned leave to two decimals at exit"),joiner_proration:_t("New joiner"),exit_proration:_t("The month they leave counts as"),
            carry_basis:_t("Carried over"),workflow_mode:_t("How people ask")};
        const keys=["annual_days","joiner_proration","month_cutoff","carry_basis","carry_cap","opening_cap","exit_proration","round_exit_days",
            "exit_divisor","exit_cashout_cap","overtime_policy_enabled","overtime_monthly_limit","overtime_annual_limit",
            "overtime_extended_limit_authority","workflow_mode","workflow_authority_ref","notice_from_days","interpretation_notes"];
        const equal=(a,b)=>a===b || (!a && !b);
        for (const key of keys) {
            if (!equal(base[key],this.p[key])) result.push({label:label[key],before:display(key,base[key]),after:display(key,this.p[key])});
        }
        const previous=new Map(base.kinds.map(k=>[k.category,k]));
        const current=new Map(this.state.kinds.map(k=>[k.category,k]));
        for (const cat of new Set([...previous.keys(),...current.keys()])) {
            const old=previous.get(cat),now=current.get(cat),name=this.cats[cat];
            if (!old || !now) {result.push({label:name,before:old ? this.pay(old) : _t("Not on the policy"),after:now ? this.pay(now) : _t("Removed")});continue;}
            for (const key of ["quantity","counting","limit_period","max_request_days","medical_after_days","event_evidence_required","review_reason","source_pages","pay_treatment","pay_funding","paid_fraction","employer_paid_fraction"]) {
                if (key==="quantity" && cat==="annual" || equal(old[key],now[key])) continue;
                if (["pay_funding","paid_fraction","employer_paid_fraction"].includes(key) && old.pay_treatment!==now.pay_treatment) continue;
                result.push({label:_t("%(kind)s · %(field)s",{kind:name,field:label[key]}),
                    before:key==="pay_treatment" ? this.pay(old) : display(key,old[key]),
                    after:key==="pay_treatment" ? this.pay(now) : display(key,now[key])});
            }
        }
        return result;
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
        return {record,field,label,error:this.state.err?.field===field ? this.state.err.message : false,disabled:this.readonly,onChange:(key,value)=>this.change(record,key,value),...extra};
    }
    choice(field,options,usual) {
        return {options,usual,value:this.p[field],disabled:this.readonly,onChange:value=>this.change(this.p,field,value)};
    }
    get prevEnd() {
        if (!this.data.base || !this.p.effective_from) return "";
        const end = new Date(this.p.effective_from+"T12:00:00Z");
        if (!Number.isFinite(end.getTime())) return "";
        end.setUTCDate(end.getUTCDate()-1);
        return _t("Today’s policy ends on %s, the day before this one starts.",shortDate(end.toISOString().slice(0,10)));
    }
    get noticeProps() {
        return this.field(this.p,"notice_from_days",_t("Days"),{type:"number",step:1,hint:_t("From this many days in one request. 0 = never.")});
    }
    get maternityNote() {
        // Country rules that are law, not settings (pb_timeoff _pb_maternity_cap).
        return {IN:_t("12 weeks from the third child."),VN:_t("One more month for each extra child in the birth.")}[this.p.country_code] || "";
    }
    get placeholders() {
        return {name:_t("e.g. India · Annual leave"),document:_t("e.g. Time Off Policy v1.0"),
            hours:_t("e.g. Labour office letter, 3 Mar"),approval:_t("e.g. HR Head, email of 12 Nov"),
            notes:_t("Anything the written policy leaves open")};
    }
    async refreshLimits() {
        const vals = {...this.p};
        try {
            await this.studio.ask("limits",v=>this.orm.silent.call(MODEL,"carry_limits",[v]),[vals],
                limits=>{ this.data.limits_by_year = limits; });
        } catch { /* A successful save also returns all four limits. */ }
    }
}
registry.category("actions").add("pb_leave_policy_studio",PbLeavePolicyStudio);
