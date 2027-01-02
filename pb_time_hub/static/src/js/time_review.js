/** @odoo-module **/
import { Component, useState, useRef, onWillUnmount, toRaw } from '@odoo/owl';
import { useService } from '@web/core/utils/hooks';
import { useFilterKit } from '@pb_filter_kit/js/filter_kit';
import { PbFilterLayout } from '@pb_filter_kit/js/filter_components';
import { dayLabel } from '@pb_wf_kit/js/wf_time_picker';
import { _t } from '@web/core/l10n/translation';
import { DaySheet } from './day_sheet';
import { hoursText, minutesText } from './hours_format';
import { ic } from '@pb_import_kit/js/import_icons';

const MODEL = 'pb.time.review';
const iso = d => `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;
// TIMESHEETS S4: the kinds of hours, in the order the buttons show them
const ORDER = ['normal', 'overtime', 'approved', 'excess', 'bonus', 'night'];
// one cell's bar is measured against a 12-hour day
const BAR_HOURS = 12;
const QUIET = ['leave', 'day_off', 'absent', 'holiday'];

export class TimeReview extends Component {
    static template = 'pb_time_hub.TimeReview';
    static components = { PbFilterLayout, DaySheet };
    static props = { view: String, onPerson: Function, onOpenLens: { type: Function, optional: true },
        onRange: { type: Function, optional: true }, '*': true };
    setup() {
        this.orm = useService('orm');
        this.notification = useService('notification');
        this.action = useService('action');
        this.ctxSvc = useService('wf_context');
        this.scroll = useRef('scroll');
        this.slider = useRef('slider');
        this.state = useState({ period: 'week', anchor: this.ctxSvc.state.weekStart,
            focus: 'all', data: null, busy: true, offset: 0,
            sheet: null, exportBusy: '', error: '',
            // TIMESHEETS S4: the person's own choices, remembered on their
            // user settings (`save_prefs`); the first answer brings them
            show: ['overall'], clock: true, style: 'decimal' });
        this._prefsSeen = false;
        // The kit's first call runs before the screen is shown: do not hold the
        // screen back for the hours, show the loading rows instead (S4).
        this._firstLoad = true;
        this.kit = useFilterKit({ model: MODEL, noun: _t('employees'), onChange: () => {
                this.state.offset = 0;
                const loading = this.load();
                if (this._firstLoad) { this._firstLoad = false; return; }
                return loading; },
            initial: this.ctxSvc.state.departmentId ? {filters: {department: [this.ctxSvc.state.departmentId]}} : null });
        this._seq = 0;
        this._cells = new Map();
        this._cellsKey = null;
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
    /** "Mon" / "Th 2": the weekday of the one day formatter, in the reader's language */
    weekdayText(day) {
        const full = dayLabel(day);
        const at = full.indexOf(` ${this.dayNumber(day)} `);
        return at > 0 ? full.slice(0, at) : full;
    }
    /** the Timeline's Mon … Sun heads, from a known Monday (14 Dec 2026) */
    get weekHeads() {
        return ['2026-12-14', '2026-12-15', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-19', '2026-12-20']
            .map((d) => this.weekdayText(d));
    }
    /** the switch shows 8.5 written each way, in the reader's own number style */
    get styleSamples() { return { decimal: hoursText(8.5, 'decimal'), hm: hoursText(8.5, 'hm') }; }
    get pageEnd() { return Math.min(this.state.offset+100,this.state.data?.count || 0); }
    /** every hours figure on this screen goes through the one helper (S4) */
    fmt(n) { return hoursText(n, this.state.style); }
    /** a total: in "8 h 30 min" it is the sum of the whole minutes of the
     *  cells (the server adds them), so it equals what the cells show (C4) */
    fmtTotal(totals, minutes, key) {
        if (this.state.style === 'hm' && minutes) { return minutesText(minutes[key], 'hm'); }
        return this.fmt((totals || {})[key]);
    }
    // TIMESHEETS S3/S4: the easier names (owner decision 18 Dec 2026); fix
    // round 1 (B2): the buttons use the short name, the full one on hover
    get measures() {
        const w = this.words;
        const one = (key, label, short) => ({ key, label: (w[key] && w[key].label) || label, short: (w[key] && w[key].short) || short });
        return [one('normal', _t('Normal hours'), _t('Normal')), one('overtime', _t('Overtime worked'), _t('Overtime')),
            one('approved', _t('Overtime approved'), _t('OT approved')), one('excess', _t('Over the limit (estimate)'), _t('Over limit')),
            one('bonus', _t('Bonus hours approved'), _t('Bonus')), one('night', _t('Night hours'), _t('Night'))]; }
    /** the grid's own words from the server (short words such as "Leave"
     *  mean other things in other apps; fix round 1) */
    get words() { return (this.state.data && this.state.data.words) || {}; }
    word(key, fallback) { return this.words[key] || fallback; }
    get periods() { return [{key:'week',label:_t('Week')},{key:'fortnight',label:_t('Fortnight')},{key:'month',label:_t('Month')}]; }
    get range() {
        const d = new Date(`${this.state.anchor}T12:00:00`);
        if (this.state.period === 'month') return [iso(new Date(d.getFullYear(),d.getMonth(),1)),iso(new Date(d.getFullYear(),d.getMonth()+1,0))];
        d.setDate(d.getDate() - ((d.getDay()+6)%7));
        const last = new Date(d); last.setDate(last.getDate()+(this.state.period==='fortnight'?13:6));
        return [iso(d),iso(last)];
    }
    /** "Mon 14 Dec – Sun 20 Dec 2026": the period picker is the one place the
     *  year is written; both ends carry it when the period crosses a year. */
    get label() { const [a,b]=this.range; const cross=a.slice(0,4)!==b.slice(0,4);
        return `${dayLabel(a,cross)} – ${dayLabel(b,true)}`; }
    get crossYear() { const [a,b]=this.range; return a.slice(0,4)!==b.slice(0,4); }
    dayText(iso) { return dayLabel(iso, this.crossYear); }
    tileLabel(d) { return _t('Open %(day)s: %(n)s people with clock records', {day: this.dayText(d.date), n: d.people})
        + (d.fix ? ` · ${_t('%s to fix', d.fix)}` : ''); }
    get days() { return this.state.data?.calendar || []; }
    get rows() { return this.state.data?.rows || []; }
    get blanks() { return this.days.length ? Array.from({length:(new Date(`${this.days[0].date}T12:00:00`).getDay()+6)%7},(_,i)=>i) : []; }
    get args() { const q = this.kit.query; return [...this.range,q.filters,q.search,q.sort,this.state.focus]; }
    async load() {
        const seq = ++this._seq;
        const paging = this._samePeople; this._samePeople = false;
        this.state.busy = true; this.state.error = ''; this.state.sheet = null;
        try { const data = await this.orm.call(MODEL,'get_period',[...this.args,this.state.offset]);
            if(seq===this._seq) {
                if (!this._prefsSeen && data.prefs) {
                    this._prefsSeen = true;
                    Object.assign(this.state, { show: data.prefs.show, clock: data.prefs.clock, style: data.prefs.style });
                }
                this.state.data=data;
                if (data.fix === null) { this._loadCounts(seq, paging); }
                else { this._tellRange(data.fix, Object.fromEntries((data.calendar || []).map((d) => [d.date, d.fix || 0]))); }
            }
        } catch(e) { if(seq===this._seq) this.state.error=this._errorText(e, _t('Could not load attendance. Please try again.')); }
        finally { if(seq===this._seq) this.state.busy=false; }
    }
    /** Fix round 2: the whole period's "N to fix" (the Exceptions tab's own
     *  number) comes in a second call, so the grid shows first. Turning a
     *  page reuses the last answer (same period, filters and people); any
     *  other reload asks again. */
    async _loadCounts(seq, paging) {
        const [start, end, filters, search, , focus] = this.args;
        const key = JSON.stringify([start, end, filters, search, focus]);
        let counts = paging && this._counts && this._counts.key === key ? this._counts.value : null;
        if (!counts) {
            try { counts = await this.orm.call(MODEL, 'get_period_counts', [start, end, filters, search, focus]); }
            catch { counts = null; }
            if (counts) { this._counts = { key, value: counts }; }
        }
        if (seq !== this._seq || !this.state.data) { return; }
        // a failed count must not leave "… to fix" spinning for ever
        if (!counts) { this.state.data.fix = false; this._tellRange(null, null); return; }
        this.state.data.fix = counts.fix;
        for (const d of this.state.data.calendar || []) { d.fix = counts.days[d.date] || 0; }
        this._tellRange(counts.fix, counts.days);
    }
    /** TIMESHEETS S5 (+ stages 4 + 5 merged): tell the hub which period,
     *  filters, search and "Show" choice are in view, AND this screen's own
     *  "N to fix" for them, so the path-to-payroll strip counts the same
     *  people and shows the same number without asking the engine again. */
    _tellRange(fix, days) {
        if (!this.props.onRange) { return; }
        const q = this.kit.query;
        const first = days ? (Object.keys(days).filter((d) => days[d] > 0).sort()[0] || false) : false;
        this.props.onRange(this.range[0], this.range[1], {
            filters: JSON.parse(JSON.stringify(toRaw(q.filters || {}))),
            search: q.search || "",
            focus: this.state.focus || "all",
            fix: (typeof fix === "number") ? { n: fix, first } : null,
        });
    }
    _errorText(e, fallback) {
        const msg = e && e.data && e.data.message;
        return (msg && !/Traceback|odoo|\.py/i.test(msg)) ? msg : fallback;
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
    page(n) {this.state.offset=Math.max(0,this.state.offset+n*100);this._samePeople=true;this.load();}
    cell(row,date) {return row.days[date] || null;}

    // ------------------------------------------------ S4: the buttons
    get isOverall() { return this.state.show[0] === 'overall'; }
    get shownMeasures() { return this.isOverall ? [] : this.measures.filter(m => this.state.show.includes(m.key)); }
    isOn(key) { return !this.isOverall && this.state.show.includes(key); }
    /** times show under the hours when switched on (Overall too; fix round 1, B2) */
    get showTimes() { return this.state.clock; }
    setOverall() { if (this.isOverall) { return; } this.state.show = ['overall']; this.savePrefs(); }
    toggleMeasure(key) {
        let show = this.isOverall ? [] : this.state.show.filter(k => k !== key);
        if (this.isOverall || show.length === this.state.show.length) { show = [...show, key]; }
        show = ORDER.filter(k => show.includes(k));
        this.state.show = show.length ? show : ['overall'];
        this.savePrefs();
    }
    toggleClock() { this.state.clock = !this.state.clock; this.savePrefs(); }
    setStyle(style) { if (this.state.style === style) { return; } this.state.style = style; this.savePrefs(); }
    savePrefs() {
        const { show, clock, style } = this.state;
        // a choice that cannot be saved still works on this screen
        this.orm.silent.call(MODEL, 'save_prefs', [{ show: [...show], clock, style }]).catch(() => {});
    }
    get clockTitle() { return _t('Show first clock-in and last clock-out'); }

    // ------------------------------------------------ S4: one cell
    /** What a cell shows, worked out once per load and choice (a month of
     *  100 people is 3,100 cells; the grid re-renders on every state change). */
    cellView(row, date) {
        const raw = toRaw(this.state.data);
        const key = `${this.state.show.join(',')}|${this.state.clock}|${this.state.style}|${this.props.view}`;
        if (this._cellsFor !== raw || this._cellsKey !== key) {
            this._cells = new Map(); this._cellsFor = raw; this._cellsKey = key;
        }
        const id = `${row.id}|${date}`;
        let v = this._cells.get(id);
        if (!v) { v = this._cellView(toRaw(row), date); this._cells.set(id, v); }
        return v;
    }
    _cellView(row, date) {
        const c = row.days[date];
        const day = this.dayText(date);
        if (!c) { return { empty: true, cls: '', title: `${row.name} · ${day}` }; }
        // THE status, from the server: the day sheet's own rule (fix round 1, A1)
        const status = c.status || '';
        const quiet = QUIET.includes(status) && !ORDER.some(k => c[k]);
        const fix = status === 'fix';
        const v = { empty: false, status, quiet, fix, overall: this.isOverall, edited: !!c.edited,
            cls: { 'has-issue': status === 'review', 'has-fix': fix, 'is-edited': !!c.edited, 'is-quiet': quiet } };
        const bits = [row.name, day];
        if (c.needs_shift) {
            const label = _t("Check shift");
            return { quiet: true, cls: 'has-issue', status: 'review', tag: label,
                title: bits.join(' · ') + ' · ' + label, fix: false };
        }
        if (quiet) {
            v.tag = c.tag || '';
        } else if (c.pending_update) {
            v.pending = true;
        } else if (this.isOverall) {
            // the main number is the hours clocked ("Normal hours", stage 3's
            // meaning); overtime is a small labelled tag, never "9.17 +5" (B1).
            // A day with no finished punch has no hours yet: the times and
            // the status say it.
            v.normal = (c.normal || c.overtime) ? this.fmt(c.normal) : '';
            v.ot = c.overtime ? _t('OT %s', this.fmt(c.overtime)) : '';
            v.otTitle = c.overtime ? `${_t('Overtime worked')} ${this.fmt(c.overtime)}` : '';
            // the bar is the hours clocked; overtime is the amber end of it
            const scale = Math.max(BAR_HOURS, c.normal || 0);
            const o = Math.min(c.overtime || 0, c.normal || 0);
            const n = ((c.normal || 0) - o) / scale * 100;
            const night = Math.min(100, (c.night || 0) / scale * 100);
            v.bar = (c.normal || 0) ? { n: `width:${n}%`, o: `width:${o / scale * 100}%`, night: night ? `width:${night}%` : '' } : null;
            for (const m of this.measures) { if (c[m.key]) { bits.push(`${m.label} ${this.fmt(c[m.key])}`); } }
        } else {
            v.values = this.shownMeasures.map(m => ({ key: m.key, text: this.fmt(c[m.key]), zero: !c[m.key] }));
            for (const m of this.shownMeasures) { bits.push(`${m.label} ${this.fmt(c[m.key])}`); }
        }
        if (this.showTimes && !quiet && (c.punches.length || status === 'review' || fix)) {
            const missing = !c.punches.length;
            v.times = { in: c.clock_in || '', out: c.clock_out || '', next: !!c.out_next_day,
                        noIn: missing, noOut: !c.clock_out };
            bits.splice(2, 0, `${c.clock_in || _t('No clock-in')} – ${c.clock_out || _t('No clock-out')}${c.out_next_day ? ' ' + _t('next day') : ''}`);
        }
        // a day to fix shows the Fix chip (its own button); others a dot
        if (status && !fix && (this.isOverall || status === 'review')) { v.dot = `s-${status}`; }
        const word = quiet ? (c.tag || '') : (c.label || '');
        if (word && !bits.includes(word)) { bits.push(word); }
        if (c.edited) { bits.push(this.word('hand', _t('By hand'))); }
        v.title = bits.filter(Boolean).join(' · ');
        v.fixLabel = fix ? _t('Fix on the Exceptions tab: %(name)s, %(day)s, %(what)s', { name: row.name, day, what: c.label || '' }) : '';
        return v;
    }
    /** a day or the whole period, in the same shape as a cell (totals) */
    sumView(totals, minutes) {
        const t = totals || {};
        const f = (k) => this.fmtTotal(t, minutes, k);
        if (this.isOverall) {
            return { overall: true, normal: f('normal'), ot: t.overtime ? _t('OT %s', f('overtime')) : '',
                     otTitle: t.overtime ? `${_t('Overtime worked')} ${f('overtime')}` : '' };
        }
        return { overall: false, values: this.shownMeasures.map(m => ({ key: m.key, label: m.label, text: f(m.key), zero: !t[m.key] })) };
    }
    get legend() {
        const keys = [];
        const m = Object.fromEntries(this.measures.map((x) => [x.key, x.label]));
        if (this.isOverall) {
            keys.push({ cls: 'b-n', label: m.normal }, { cls: 'b-o', label: m.overtime },
                      { cls: 'b-night', label: m.night },
                      { cls: 'd s-ok', label: this.word('ok', _t('All good')) });
        }
        keys.push({ cls: 'fx', label: this.word('fix', _t('opens the Exceptions tab on that day')) },
                  { cls: 'd s-review', label: this.word('review', _t('Needs a look')) });
        if (this.isOverall) {
            keys.push({ cls: 'd s-leave', label: this.word('leave', _t('Leave')) },
                      { cls: 'd s-day_off', label: this.word('day_off', _t('Day off')) },
                      { cls: 'd s-absent', label: this.word('absent', _t('Absent')) },
                      { cls: 'd s-holiday', label: this.word('holiday', _t('Public holiday')) });
        }
        keys.push({ cls: 'ed', label: this.word('hand', _t('By hand')) });
        return keys;
    }

    // TIMESHEETS S3: every door opens the day sheet: a day (Timeline), a
    // person (Hours grid name: their whole period), a cell (that person, that
    // day open). One component, one call (`get_day` with sheet=True).
    openCell(row,day) {this.state.sheet={key:Date.now(),day,personId:row.id,expandDay:day};}
    openEmployee(row) {this.state.sheet={key:Date.now(),day:this.range[0],personId:row.id,expandDay:false};}
    openDay(day) {this.state.sheet={key:Date.now(),day,personId:false,expandDay:false};}
    closeSheet(day) {
        const was=this.state.sheet; this.state.sheet=null;
        // focus goes back to the day that is showing (the arrows may have moved it)
        if(was && !was.personId && this.props.view==='timeline') {
            setTimeout(()=>{const el=document.querySelector(`.pbtr-day[data-day="${day||was.day}"]`); if(el) el.focus();},0);
        } else if (was && was.personId && was.expandDay) {
            // S4: and to the grid cell that opened it
            setTimeout(()=>{const el=document.querySelector(`.pbtr-cell[data-cell="${was.personId}|${was.expandDay}"]`); if(el) el.focus();},0);
        }
    }
    openExceptions(employeeId, day) {
        this.state.sheet=null;
        // S4: that person AND that single day
        if(this.props.onOpenLens) this.props.onOpenLens('exceptions',{employee_id:employeeId,date:day,only_day:day});
    }
    // the slider follows the scroll without re-rendering the grid (S4)
    scrollTo(ev) {const el=this.scroll.el; if(el) el.scrollLeft=(el.scrollWidth-el.clientWidth)*Number(ev.target.value)/100;}
    onScroll() {const el=this.scroll.el, s=this.slider.el; if(el && s) s.value=String((el.scrollLeft/Math.max(1,el.scrollWidth-el.clientWidth))*100);}
    scrollStep(n) {this.scroll.el?.scrollBy({left:n*400,behavior:'smooth'});}
    editWeek() {this.action.doAction('pb_hr_workforce.action_pb_attendance_weekgrid');}
    /** "Download Excel" follows the screen; the Timeline's file is Overall. */
    get exportView() {
        const { show, clock, style } = this.state;
        return this.props.view === 'grid' ? { show: [...show], clock, style } : { show: ['overall'], clock: true, style };
    }
    exportFile() { return this._download('view', 'export_view', [...this.args], { view: this.exportView }); }
    exportFull() { return this._download('full', 'export_period', [...this.args], {}); }
    async _download(kind, method, args, kwargs) {
        if (this.state.exportBusy) { return; }
        this.state.exportBusy=kind;
        try {const data=await this.orm.call(MODEL,method,args,kwargs);
            const bytes=Uint8Array.from(atob(data.content),c=>c.charCodeAt(0));
            const url=URL.createObjectURL(new Blob([bytes],{type:'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'}));
            const a=document.createElement('a');a.href=url;a.download=data.filename;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
        }catch(e){this.notification.add(this._errorText(e, _t('The file could not be made. Please try again.')),{type:'danger'});}
        finally{this.state.exportBusy='';}
    }
}
