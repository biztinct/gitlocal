/** @odoo-module **/
import { Component, onWillStart, onWillUnmount, useState } from '@odoo/owl';
import { deserializeDate, formatDate } from '@web/core/l10n/dates';
import { registry } from '@web/core/registry';
import { useService } from '@web/core/utils/hooks';
import { _t } from '@web/core/l10n/translation';
import { GsField, GsSwitchRow, GsExample } from '@pb_guided_studio/js/parts';
import { gsIcon } from '@pb_guided_studio/js/icons';
import { INPLACE } from '@pb_settings/js/settings_inplace';

const copy = value => JSON.parse(JSON.stringify(value));
const options = pairs => pairs.map(([value, label]) => ({value, label}));
export class WorkRules extends Component {
    static template = 'pb_attendance_policy.WorkRules';
    static components = { GsField, GsSwitchRow, GsExample };
    static props = ['*'];
    icon = gsIcon;
    displayDate(value) {
        return value ? formatDate(deserializeDate(value), {format: "d LLL yyyy"}) : "";
    }
    setup() {
        this.orm = useService('orm');
        this.notification = useService('notification');
        this.action = useService('action');
        this.state = useState({week:null, weekError:"", loading: true, busy: false, error: '', data: null, dirty: false, progressBusy: false, progressError: '',
            sample: {first: '07:30', last: '18:54', next: false, week_used: 40, template_id: ''}, examples: [], previewBusy: false,
            people: [], arrangements: [], search: '', offset: 0, total: 0, selected: null, employeeError: '',
            review: {plan: null, first: '', last: '', offset: 0, search: '', rows: [], total: 0, error: '', busy: false}});
        this.alive = true;
        this.sequence = 0;
        this.warn = event => { if (this.state.dirty) { event.preventDefault(); event.returnValue = ''; } };
        window.addEventListener('beforeunload', this.warn);
        onWillStart(() => this.load());
        onWillUnmount(() => { this.alive = false; clearTimeout(this.timer); clearTimeout(this.progressTimer); window.removeEventListener('beforeunload', this.warn); });
    }
    basis = options([['shift', _t('After the shift ends')], ['daily', _t('After a daily total')], ['weekly', _t('After a weekly total')]]);
    methods = options([['exact', _t('Count each minute')], ['blocks', _t('Count full blocks')], ['bands', _t('Use finish times')]]);
    minimumModes = options([['all', _t('Count all the time once reached')], ['above', _t('Count only time above the minimum')]]);
    shiftChoices = options([['roster', _t('Use the published roster')], ['auto', _t('Match the shift from punches')]]);
    allowanceChoices = options([['unchanged', _t('Keep the allowance')], ['day', _t('Remove one day for each affected day')], ['month', _t('Remove the monthly allowance once')]]);
    absenceChoices = options([['unpaid', _t('Unpaid until corrected')], ['review', _t('Ask HR before payroll')]]);
    kinds = options([['group', _t('Overtime group')], ['afternoon', _t('Approved afternoon')], ['short_day', _t('Shorter paid day')], ['early_work', _t('Early work')], ['probation', _t('Probation worked days')], ['ot_change', _t('Overtime change for one day')]]);
    async load() {
        this.state.loading = true;
        try {
            const data = await this.orm.call('pb.work.rules', 'load_settings', []);
            if (!this.alive) return;
            this.state.data = data; this.state.error = ''; this.state.dirty = false;
            this.state.sample.template_id = String(data.values.match_templates?.[0] || '');
            this.state.review.first = data.date_from;
            this.state.review.last = data.date_from;
            this.scheduleProgress();
            await this.example();
        } catch (e) { this.state.error = this.message(e); }
        finally { this.state.loading = false; }
    }
    message(e) { return e?.data?.message || _t('Could not finish. Check your connection and try again.'); }
    get disabled() { return this.state.busy || !this.state.data?.can_edit; }
    async loadWeek(event) {
        if (!event.target.open || this.state.week) return;
        try {
            const data = await this.orm.call('pb.work.rules', 'week_options', []);
            this.state.week = {...data, choice:String(data.current), include:false, first:data.today, last:data.today};
        } catch(e) { this.state.weekError = this.message(e); }
    }
    get weekOptions() {
        return [{value:'0', label:_t('Choose a week for each person')},
            ...this.state.week.choices.map(w => ({value:String(w.id), label:w.name}))];
    }
    weekChange(key, value) {
        const w = this.state.week;
        w[key] = value;
        if (w.choice === '0') w.include = false;
        w.saved = ''; w.preview = null;
        this.state.weekError = '';
    }
    async saveWeek() {
        const w = this.state.week;
        this.state.busy = true;
        this.state.weekError = '';
        try {
            const reply = await this.orm.call('pb.work.rules', 'set_week_default', [
                this.state.data.company_id, w.current, Number(w.choice), w.include ? w.first : false,
                w.include ? w.last : false, w.preview?.signature || false]);
            if (w.preview) {
                w.current = Number(w.choice);
                w.preview = null; w.include = false;
                w.saved = _t('Working week saved. People added: %s. Draft shifts: %s.', reply.people, reply.drafts);
            } else { w.preview = reply; }
        } catch(e) { this.state.weekError = this.message(e); w.preview = null; }
        finally { this.state.busy = false; }
    }
    get groupOptions() { return (this.state.data?.values.groups || []).map(g => ({value: g.key, label: g.name})); }
    get personOptions() { return [{value: '', label: _t('Choose an employee')}, ...this.state.people.map(p => ({value: String(p.id), label: `${p.name} · ${p.code || p.department}`}))]; }
    get templateOptions() { return this.state.data.templates.map(t => ({value: String(t.id), label: t.name})); }
    change(object, key, value) {
        if (this.disabled) return false;
        object[key] = value; this.state.dirty = true;
        clearTimeout(this.timer); this.timer = setTimeout(() => this.example(), 350);
        return true;
    }
    addGroup() {
        const groups = this.state.data.values.groups;
        let n = 1; while (groups.some(g => g.key === `group_${n}`)) n++;
        groups.push({key: `group_${n}`, name: _t('New staff group'), basis: 'shift', threshold: 8,
            method: 'exact', minimum: 0, minimum_mode: 'all', grace: 0, block: 30, required_normal: 0, allow_late: true, bands: []});
        this.state.dirty = true;
    }
    toggleTemplate(id, checked) {
        const values = this.state.data.values;
        this.change(values, 'match_templates', checked ? [...values.match_templates, id] : values.match_templates.filter(x => x !== id));
    }
    toggleBandTemplate(group, id, checked) {
        const ids = group.band_templates || [];
        this.change(group, 'band_templates', checked ? [...ids, id] : ids.filter(x => x !== id));
    }
    addBand(group) {
        const last = group.bands.at(-1);
        group.bands.push({from: last?.to || 0, to: (last?.to || 0)+30, count: last?.to || 0});
        this.state.dirty = true;
    }
    toggleRowTemplate(row, id, checked) {
        const ids = row.templates || [];
        this.change(row, 'templates', checked ? [...ids, id] : ids.filter(x => x !== id));
    }
    addOvertimeBreak() {
        this.change(this.state.data.values, 'overtime_breaks', [...(this.state.data.values.overtime_breaks || []), {start: '23:30', minutes: 60}]);
    }
    removeOvertimeBreak(index) {
        this.change(this.state.data.values, 'overtime_breaks', this.state.data.values.overtime_breaks.filter((_, i) => i !== index));
    }
    removeBand(group, index) { group.bands.splice(index, 1); this.state.dirty = true; this.example(); }
    minute(text) { const [h, m] = text.split(':').map(Number); return h*60+m; }
    get sampleShift() {
        return this.state.data.templates.find(t => String(t.id) === String(this.state.sample.template_id));
    }
    clockText(minutes) {
        return `${String(Math.floor(minutes / 60) % 24).padStart(2, '0')}:${String(minutes % 60).padStart(2, '0')}`;
    }
    get sampleDescription() {
        const t = this.sampleShift;
        return t ? `${this.clockText(t.start)}–${this.clockText(t.normal_end)}${t.normal_end >= 1440 ? _t(' next day') : ''}` : _t('Choose a shift to try its hours.');
    }
    selectSampleShift() {
        const t = this.sampleShift;
        if (t) { this.state.sample.first = this.clockText(t.start); this.state.sample.last = this.clockText(t.normal_end); this.state.sample.next = t.normal_end >= 1440; }
        this.example();
    }
    async example() {
        const token = ++this.sequence;
        this.state.previewBusy = true;
        try {
            const s = this.state.sample;
            const t = this.sampleShift;
            if (!t?.has_rules) { this.state.examples = []; this.state.previewError = _t('Choose a shift with confirmed attendance rules.'); return; }
            const result = await this.orm.call('pb.work.rules', 'preview', [copy(this.state.data.values), {
                start: t.start, normal_end: t.normal_end, end: t.end, first: this.minute(s.first),
                last: this.minute(s.last)+(s.next ? 1440 : 0), breaks: t.breaks, week_used: Number(s.week_used), template_id: Number(s.template_id) || false}]);
            if (this.alive && token === this.sequence) { this.state.examples = result; this.state.previewError = ''; }
        } catch(e) { if (this.alive && token === this.sequence) this.state.previewError = this.message(e); }
        finally { if (this.alive && token === this.sequence) this.state.previewBusy = false; }
    }
    async save(activate) {
        if (this.disabled) return;
        this.state.busy = true; this.state.error = '';
        try {
            const d = this.state.data;
            this.state.data = await this.orm.call('pb.work.rules', 'save_settings', [d.company_id, d.revision,
                {name: d.name, date_from: d.date_from, values: copy(d.values)}, activate]);
            this.state.dirty = false;
            this.scheduleProgress();
            this.notification.add(activate ? _t('Rules activated. Attendance updates will run in the background.') : _t('Draft saved. Current calculations are unchanged.'), {type: 'success'});
        } catch(e) { this.state.error = this.message(e); }
        finally { this.state.busy = false; }
    }
    scheduleProgress() {
        clearTimeout(this.progressTimer);
        if (this.alive && this.state.data?.state === 'active' && this.state.data.recalculation?.queued) {
            this.progressTimer = setTimeout(() => this.refreshProgress(), 10000);
        }
    }
    async refreshProgress(retry = false) {
        if (!this.state.data?.id || this.state.progressBusy) return;
        const id = this.state.data.id;
        this.state.progressBusy = true;
        try {
            const result = await this.orm.call('pb.work.rules', retry ? 'retry_attendance' : 'attendance_progress', [[id]]);
            if (this.alive && this.state.data.id === id) {
                this.state.data.recalculation = result; this.state.progressError = '';
            }
        } catch(e) { if (this.alive) this.state.progressError = this.message(e); }
        finally {
            if (this.alive) { this.state.progressBusy = false; this.scheduleProgress(); }
        }
    }
    get updatePercent() {
        const p = this.state.data?.recalculation;
        return p?.total ? Math.round(100 * (p.total - p.queued) / p.total) : 100;
    }
    onPeopleToggle(ev) { if (ev.target === ev.currentTarget && ev.target.open) this.people(); }
    onPeopleKey(ev) { if (ev.key === 'Enter') this.people(); }
    async people(reset = true) {
        if (reset) this.state.offset = 0;
        try {
            const data = await this.orm.call('pb.work.arrangement', 'employee_settings', [this.state.search, this.state.offset]);
            Object.assign(this.state, data); this.state.employeeError = '';
        } catch(e) { this.state.employeeError = this.message(e); }
    }
    async page(delta) { this.state.offset = Math.max(0, this.state.offset+delta); await this.people(false); }
    newArrangement() {
        this.state.selected = {employee_id: '', kind: 'group', date_from: this.state.data.date_from, date_to: '',
            group_key: this.state.data.values.groups[0].key, required_work_hours: 7, paid_normal_hours: 8,
            early_limit_hours: 0.5, probation_days: 6, full_day_hours: 8, overtime_hours: 0, reason: ''};
    }
    editArrangement(row) { this.state.selected = {...copy(row), employee_id: String(row.employee_id[0]), date_to: row.date_to || ''}; }
    kindName(key) { return this.kinds.find(k => k.value === key)?.label || ''; }
    async savePerson() {
        const record = copy(this.state.selected), id = record.id || false;
        delete record.id; record.employee_id = Number(record.employee_id); record.date_to ||= false;
        delete record.progress;
        if (record.kind === 'ot_change') record.date_to = record.date_from;
        this.state.busy = true;
        try {
            await this.orm.call('pb.work.arrangement', 'save_employee', [this.state.data.company_id, record, id]);
            this.state.selected = null; await this.people(false);
            this.notification.add(_t('Employee setting saved. Recalculate affected open attendance before payroll.'), {type: 'success'});
        } catch(e) { this.state.employeeError = this.message(e); }
        finally { this.state.busy = false; }
    }
    hours(value) { return Number(value || 0).toLocaleString(undefined, {maximumFractionDigits: 2}); }
    get rangeBlocked() {
        const s = this.state;
        return this.disabled || s.dirty || s.review.busy || s.progressBusy ||
            !!s.data.recalculation?.queued || !!s.review.search.trim();
    }
    rangeChanged(key, value) {
        const r = this.state.review;
        r[key] = value;
        r.plan = null;
        r.error = '';
        r.rows = [];
        r.total = 0;
    }
    async runRange(confirm = false) {
        const r = this.state.review;
        if (this.rangeBlocked || (confirm && !r.plan)) return;
        const {first, last, plan} = r;
        const id = this.state.data.id;
        r.busy = true;
        r.error = '';
        try {
            const result = await this.orm.call('pb.work.rules', 'recalculate_dates',
                [[id], first, last, confirm ? plan.signature : false]);
            if (!this.alive || this.state.data.id !== id) return;
            if (confirm) {
                r.plan = null;
                r.rows = [];
                r.total = 0;
                this.state.data.recalculation = result;
                this.scheduleProgress();
            } else if (first === r.first && last === r.last && !r.search.trim()) {
                r.plan = result;
            }
        } catch (e) {
            r.plan = null;
            r.error = this.message(e);
        } finally { r.busy = false; }
    }
    async review(reset = true) {
        const r = this.state.review; if (reset) r.offset = 0;
        r.busy = true; r.error = '';
        try { Object.assign(r, await this.orm.call('hr.shift.planning', 'work_review', [r.first, r.last, r.offset, r.search])); }
        catch(e) { r.error = this.message(e); }
        finally { r.busy = false; }
    }
    async reviewPage(delta) { this.state.review.offset = Math.max(0, this.state.review.offset+delta); await this.review(false); }
    async recalculate(row, confirm = false) {
        this.state.review.busy = true;
        try { Object.assign(row, await this.orm.call('hr.shift.planning', 'work_recalculate', [[row.id], confirm ? Number(row.template_id) : false])); }
        catch(e) { this.state.review.error = this.message(e); }
        finally { this.state.review.busy = false; }
    }
}
registry.category('actions').add('pb_work_rules', WorkRules);
registry.category('pb_settings_embed').add('work_rules', {Component: WorkRules});
INPLACE['work_overtime/work_rules'] = {kind: 'builder', embed: 'work_rules', more: false};
