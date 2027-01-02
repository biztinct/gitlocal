/** @odoo-module **/
import { Component, onWillDestroy, useEffect, useState } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { localization } from "@web/core/l10n/localization";
import { useService } from "@web/core/utils/hooks";
import { GsExample, GsSplitBar, GsYearStrip } from "@pb_guided_studio/js/parts";
import { MODEL } from "./policy_home";
import { categoryNames, shortDate } from "./policy_words";

export class PolicyExample extends Component {
    static template = "pb_leave_setup.PolicyExample";
    static components = {GsExample, GsSplitBar, GsYearStrip};
    static props = ["policy","kinds","step","openKind","currency","year","studio"];
    setup() {
        this.orm = useService("orm");
        this.state = useState({inputs:{left:14,years:3,taken:6,carried:4,salary:60000,days:5,hours:38},
            answers:{},busy:false,failed:false});
        this.request = {version:0,running:false,ready:false,destroyed:false};
        useEffect(() => {
            const year = this.year;
            for (const [name,day] of [["join","03-20"],["exit","08-12"]]) {
                const prior=this.state.inputs[name];
                this.state.inputs[name]=year+"-"+(prior?.slice(5) || day);
            }
        },()=>[this.year]);
        useEffect(()=>{this.schedule();},()=>[this.signature]);
        onWillDestroy(()=>{this.request.destroyed=true;this.request.version++;});
    }
    get year() { return Number(this.props.policy.effective_from?.slice?.(0,4)) || this.props.year; }
    get kind() { return {unused:"carry",exit:"exit",kinds:"ask",overtime:"ot"}[this.props.step] || "join"; }
    get line() { return this.props.kinds.find(k=>k.category===this.props.openKind) || this.props.kinds[0]; }
    get params() {
        const i=this.state.inputs;
        const inputs = {join:{date:i.join},carry:{left:i.left,years:i.years},
            exit:{date:i.exit,taken:i.taken,carried:i.carried,salary:i.salary},
            ask:{category:this.line?.category,days:i.days},ot:{hours:i.hours}};
        return [this.props.policy,this.props.kinds,this.kind,inputs[this.kind]];
    }
    get signature() { return JSON.stringify(this.params); }
    schedule() {
        this.request.version++;
        this.request.ready=false;
        this.state.busy=true;
        this.state.failed=false;
        this.props.studio.later("example",250,()=>{this.request.ready=true;this.run();});
    }
    async run() {
        if (this.request.running || this.request.destroyed || !this.request.ready) return;
        this.request.ready=false;
        this.request.running=true;
        const version=this.request.version, kind=this.kind;
        try {
            await this.props.studio.ask("example",(...args)=>this.orm.silent.call(MODEL,"example",args),
                JSON.parse(this.signature),answer=>{
                    if (this.request.version===version) this.state.answers[kind]=answer;
                });
        } catch {
            if (!this.request.destroyed && this.request.version===version) this.state.failed=true;
        } finally {
            this.request.running=false;
            if (!this.request.destroyed && this.request.version===version) this.state.busy=false;
            if (this.request.ready) this.run();
        }
    }
    get title() { return {join:_t("A new joiner"),carry:_t("At the end of the year"),exit:_t("Someone who leaves"),
        ask:_t("A request"),ot:_t("A busy month")}[this.kind]; }
    get inputs() {
        const y=this.year;
        const dates=(key,label)=>({key,label,type:"date",min:y+"-01-01",max:y+"-12-31"});
        const number=(key,label)=>({key,label,type:"number",min:0});
        const range=(key,label,min,max)=>({key,label,type:"range",min,max});
        return {join:[dates("join",_t("Joins on"))],
            carry:[number("left",_t("Days left on 31 Dec")),range("years",_t("Year of service"),1,6)],
            exit:[dates("exit",_t("Last day")),number("taken",_t("Days taken this year")),
                number("carried",_t("Carried in")),number("salary",_t("Monthly pay"))],
            ask:[range("days",_t("Asks for"),1,20)],
            ot:[range("hours",_t("Overtime this month"),0,60)]}[this.kind];
    }
    get out() { return this.state.answers[this.kind]; }
    num(n) { return new Intl.NumberFormat(localization.code?.replace("_","-"),{maximumFractionDigits:2}).format(n); }
    money(n) {
        const c=this.props.currency;
        const value=new Intl.NumberFormat(localization.code?.replace("_","-"),{maximumFractionDigits:c.digits}).format(n);
        return c.position==="after" ? value+" "+c.symbol : c.symbol+value;
    }
    get headline() {
        const o=this.out;
        if (this.kind==="join") return o.days===null ? _t("HR decides") : _t("%s days",this.num(o.days));
        if (this.kind==="exit") return o.months===null ? _t("HR decides") : this.money(o.amount);
        if (this.kind==="carry") return _t("%(carried)s carried, %(lost)s lost",{carried:this.num(o.carried),lost:this.num(o.lost)});
        if (this.kind==="ot") return o.over ? _t("%s h over the cap",this.num(o.over)) : _t("%s h can be paid",this.num(o.payable));
        return o.over_request || o.over_limit ? _t("Over the limit") : _t("Within the limits");
    }
    get caption() {
        const o=this.out, i=this.state.inputs;
        if (this.kind==="join") {
            if (o.days===null) return this.props.policy.joiner_proration==="monthly" ?
                _t("This person starts after the first of the month.") : _t("HR enters the days for a mid-year joiner.");
            return _t("of annual leave in %(year)s, joining %(date)s",{year:this.year,date:shortDate(i.join)});
        }
        if (this.kind==="carry") return _t("Year %(year)s of service: the limit is %(limit)s days",{year:i.years,limit:this.num(o.limit)});
        if (this.kind==="exit") return o.months===null ? _t("HR enters the months worked for a part-month leaver.") :
            _t("paid for %s unused days",this.num(o.cash));
        if (this.kind==="ask") return _t("%(days)s days of %(kind)s",{days:i.days,kind:categoryNames()[this.line?.category] || ""});
        return o.enabled ? _t("Cap: %s h a month",this.num(o.cap)) : _t("No cap is set");
    }
    get rows() {
        const o=this.out,i=this.state.inputs;
        if (this.kind==="carry") return [[_t("Starts next year with"),_t("%s days",this.num(o.next_year))]];
        if (this.kind==="exit" && o.months!==null) {
            const rows=[[_t("Earned this year"),this.num(o.earned)],[_t("Carried in"),this.num(i.carried)],
                [_t("Taken"),this.num(i.taken)],[_t("A day of pay"),this.money(o.day_pay)]];
            if (o.payback_days) rows.push([_t("Days to pay back"),this.num(o.payback_days)]);
            return rows;
        }
        if (this.kind==="ask") {
            const needed=v=>v ? _t("Needed") : _t("Not needed");
            return [[_t("Limit"),this.line?.quantity ? _t("%s days",this.num(this.line.quantity)) : _t("No limit")],
                [_t("Doctor’s note"),needed(o.note_needed)],[_t("Proof of event"),needed(o.proof_needed)],[_t("Pay"),o.pay]];
        }
        return [];
    }
    get bars() {
        const o=this.out;
        return [{value:this.kind==="carry" ? o.carried : o.payable,tone:"ok"},
            {value:this.kind==="carry" ? o.lost : o.over,tone:"over"}];
    }
    input(key,event) { this.state.inputs[key]=event.target.value; }
}
