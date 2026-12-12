/** @odoo-module **/
import { Component, useState, useRef, onWillUnmount } from '@odoo/owl';
import { useService } from '@web/core/utils/hooks';
import { useFilterKit } from '@pb_filter_kit/js/filter_kit';
import { PbFilterLayout } from '@pb_filter_kit/js/filter_components';
import { WfDrawer } from '@pb_wf_kit/js/wf_drawer';
import { ic } from '@pb_import_kit/js/import_icons';

const MODEL = 'pb.time.review';
const iso = d => `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;
export class TimeReview extends Component {
    static template = 'pb_time_hub.TimeReview';
    static components = { PbFilterLayout, WfDrawer };
    static props = { view: String, onPerson: Function, '*': true };
    setup() {
        this.orm = useService('orm');
        this.notification = useService('notification');
        this.action = useService('action');
        this.ctxSvc = useService('wf_context');
        this.scroll = useRef('scroll');
        this.state = useState({ period: 'week', anchor: this.ctxSvc.state.weekStart,
            measure: 'normal', focus: 'all', data: null, busy: true, offset: 0,
            drawer: null, exportBusy: false, error: '', scroll: 0 });
        this.kit = useFilterKit({ model: MODEL, noun: 'employees', onChange: () => { this.state.offset = 0; return this.load(); },
            initial: this.ctxSvc.state.departmentId ? {filters: {department: [this.ctxSvc.state.departmentId]}} : null });
        this._seq = 0;
        this._ctxWeek = this.ctxSvc.state.weekStart;
        this._ctxDept = this.ctxSvc.state.departmentId;
        const off = this.ctxSvc.onChange(() => {
            const ctx = this.ctxSvc.state;
            if (this._changing) return;
            if (ctx.departmentId !== this._ctxDept) {
                this._ctxDept = ctx.departmentId;
                this.kit.toggleFilters({department: ctx.departmentId ? [ctx.departmentId] : []});
            }
            if (ctx.weekStart !== this._ctxWeek) {
                this._ctxWeek = ctx.weekStart;
                this.state.anchor = ctx.weekStart;
                this.state.offset = 0;
                this.load();
            }
        });
        onWillUnmount(() => { off(); this._seq++; });
    }
    ic(n,s=15) { return ic(n,s); }
    dayNumber(day) { return parseInt(day.slice(-2), 10); }
    get pageEnd() { return Math.min(this.state.offset+100,this.state.data?.count || 0); }
    fmt(n) { return new Intl.NumberFormat(undefined,{maximumFractionDigits:2}).format(n || 0); }
    get measures() { return [{key:'normal',label:'Normal hours'}, {key:'overtime',label:'Recorded OT'},
        {key:'excess',label:'Estimated excess'}, {key:'bonus',label:'Approved bonus'},
        {key:'approved',label:'Approved OT'}, {key:'night',label:'Night premium'}]; }
    get range() {
        const d = new Date(`${this.state.anchor}T12:00:00`);
        if (this.state.period === 'month') return [iso(new Date(d.getFullYear(),d.getMonth(),1)),iso(new Date(d.getFullYear(),d.getMonth()+1,0))];
        d.setDate(d.getDate() - ((d.getDay()+6)%7));
        const last = new Date(d); last.setDate(last.getDate()+(this.state.period==='fortnight'?13:6));
        return [iso(d),iso(last)];
    }
    get label() { return this.range.map(s => new Date(`${s}T12:00:00`).toLocaleDateString(undefined,{day:'numeric',month:'short',year:'numeric'})).join(' – '); }
    get days() { return this.state.data?.calendar || []; }
    get rows() { return this.state.data?.rows || []; }
    get blanks() { return this.days.length ? Array.from({length:(new Date(`${this.days[0].date}T12:00:00`).getDay()+6)%7},(_,i)=>i) : []; }
    get args() { const q = this.kit.query; return [...this.range,q.filters,q.search,q.sort,this.state.focus]; }
    async load() {
        const seq = ++this._seq;
        this.state.busy = true; this.state.error = ''; this.state.drawer = null;
        try { const data = await this.orm.call(MODEL,'get_period',[...this.args,this.state.offset]);
            if(seq===this._seq) this.state.data=data;
        } catch(e) { if(seq===this._seq) this.state.error=e.data?.message || 'Could not load attendance. Please try again.'; }
        finally { if(seq===this._seq) this.state.busy=false; }
    }
    setPeriod(p) { this.state.period=p; this.state.offset=0; this.load(); }
    move(n) { const d=new Date(`${this.range[0]}T12:00:00`);
        if(this.state.period==='month') d.setMonth(d.getMonth()+n); else d.setDate(d.getDate()+n*(this.state.period==='fortnight'?14:7));
        this.setAnchor(iso(d)); }
    setAnchor(value) {
        this._changing=true;
        this.ctxSvc.set({day:value});
        this._ctxWeek=this.ctxSvc.state.weekStart;
        this._changing=false;
        this.state.anchor=value; this.state.offset=0; this.load();
    }
    setDate(ev) { if(ev.target.value) this.setAnchor(ev.target.value); }
    setFocus(ev) { this.state.focus=ev.target.value;this.state.offset=0;this.load(); }
    page(n) {this.state.offset=Math.max(0,this.state.offset+n*100);this.load();}
    cell(row,date) {return row.days[date] || null;}
    openCell(row,day) {this.state.drawer={title:row.name,subtitle:`${row.code} · ${day}`,rows:[{...row,cell:row.days[day]}]};}
    openEmployee(row) {
        this.state.drawer={title:row.name,subtitle:`${row.code} · ${this.label}`,
            rows:this.days.filter(day=>row.days[day.date]).map(day=>({
                ...row,id:`${row.id}:${day.date}`,date:day.date,cell:row.days[day.date],
            }))};
    }
    async openDay(day) {
        this.state.drawer={title:day,subtitle:'Loading attendance…',rows:[]};
        const target=this.state.drawer;
        try {const rows=await this.orm.call(MODEL,'get_day',[...this.range,day,...this.args.slice(2)]);
            if(this.state.drawer===target) this.state.drawer={title:day,subtitle:`${rows.length} employees with records`,rows};
        } catch(e) {this.notification.add(e.data?.message || 'Could not open the day.',{type:'danger'});}
    }
    scrollTo(ev) {const el=this.scroll.el; if(el) el.scrollLeft=(el.scrollWidth-el.clientWidth)*Number(ev.target.value)/100;}
    onScroll() {const el=this.scroll.el; if(el)this.state.scroll=(el.scrollLeft/Math.max(1,el.scrollWidth-el.clientWidth))*100;}
    scrollStep(n) {this.scroll.el?.scrollBy({left:n*400,behavior:'smooth'});}
    editWeek() {this.action.doAction('pb_hr_workforce.action_pb_attendance_weekgrid');}
    async exportFile() {
        this.state.exportBusy=true;
        try {const data=await this.orm.call(MODEL,'export_period',this.args);
            const bytes=Uint8Array.from(atob(data.content),c=>c.charCodeAt(0));
            const url=URL.createObjectURL(new Blob([bytes],{type:'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'}));
            const a=document.createElement('a');a.href=url;a.download=data.filename;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
        }catch(e){this.notification.add(e.data?.message || 'Export failed. Please try again.',{type:'danger'});}
        finally{this.state.exportBusy=false;}
    }
}
