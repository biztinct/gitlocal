"""Sudima's authorized attendance publication and historical reconstruction.

Run in Odoo shell, default rollback. Private evidence/plan is external to git.
UI equivalents: Workforce setup > Who works what > Assign working week;
Schedule / Roster review > create/edit dated shifts > Publish > Recalculate;
Time clocks > Switch clock-ins on; payroll scheme > Hours from clocks from.
Does not approve overtime, pay runs, leave, or historical payslips.
"""
import hashlib
import json
import os
from collections import Counter, defaultdict
from datetime import date, datetime, time, timedelta
from pathlib import Path
import pytz

assert env.cr.dbname == 'sudima'
root = Path(os.environ.get('SUDIMA_POSTING_ROOT', '/odoo/backups/sudima-posting-20261129'))
plan = json.loads((root / 'posting-plan.json').read_text())
audit = json.loads((root / 'audit.json').read_text())
apply = os.environ.get('SUDIMA_POSTING_APPLY') == '1'
phase = os.environ.get('SUDIMA_POSTING_PHASE', 'sample')
assert phase in ('sample', 'configure', 'rosters', 'calculate', 'connectors', 'closure_note', 'verify')
company = env['res.company'].search([('name', '=', 'Sudima Panels Vietnam')])
actor = env['res.users'].search([('login', '=', 'ash@biztinct.com')])
assert len(company) == len(actor) == 1
ctx = dict(allowed_company_ids=[company.id], tracking_disable=True, mail_create_nosubscribe=True)
def model(name): return env[name].with_user(actor).with_company(company).with_context(**ctx)
S = model('pb.workforce.setup')
R = model('hr.shift.planning')
members = model('pb.shift.pattern.member')
policy = model('pb.attendance.policy').browse(2)
assert policy.state == 'active'
shift = model('hr.shift.template').search([('company_id', '=', company.id), ('code', '=', 'SD-DAY-0730-1630')])
assert len(shift) == 1
people = {e['id']: e for e in audit['employees']}
eligible = set(plan['existing_current_ids'] + plan['new_week_ids'])
assert len(eligible) == 574 and len(plan['new_week_ids']) == 70
assert all(people[i]['source_status'] in ('Worker', 'Manager') for i in eligible)
scope = os.environ.get('SUDIMA_POSTING_SCOPE', 'current')
assert scope in ('current', 'historical_existing')
suffix = ''
if scope == 'historical_existing':
    # Former/older profiles with an already accepted week can still have
    # historical attendance. Never create their current/future rosters here.
    assert phase in ('rosters', 'calculate')
    assert os.environ.get('SUDIMA_POSTING_MONTH') in ('2026-09', '2026-10')
    eligible = {i for i, p in people.items() if p['members']
                and p['source_status'] not in ('Worker', 'Manager')}
    assert len(eligible) == 13
    suffix = '-historical-existing'
zone = pytz.timezone('Asia/Ho_Chi_Minh')
today = date(2026, 11, 29)
receipt = {'phase': phase, 'scope': scope, 'apply': apply, 'at': str(datetime.utcnow()), 'counts': {}, 'issues': []}

def protected():
    result = {}
    for table in ('hr_payslip','hr_payslip_run','hr_payslip_line','hr_contract','hr_contract_advantage',
                  'hr_formula_rule','hr_leave','hr_leave_allocation'):
        env.cr.execute('SELECT row_to_json(t)::text FROM '+table+' t ORDER BY id')
        result[table] = hashlib.sha256('\n'.join(r[0] for r in env.cr.fetchall()).encode()).hexdigest()
    return result

before = protected()
if phase == 'configure':
    receipt['assign'] = S.assign_week(plan['new_week_ids'], 3, str(today))
    result = model('pb.formula.studio').save_config_settings(7844, {'pb_clock_from': plan['payroll_from']})
    assert result.get('ok'), result
    scheme = model('hr.formula.config').browse(7844)
    assert scheme._pb_clock_mode('2026-09-01','2026-09-30') == 'before'
    assert scheme._pb_clock_mode('2026-10-01','2026-10-31') == 'before'
    receipt['clock_from'] = str(scheme.pb_clock_from)

if phase in ('sample', 'rosters'):
    # Existing reviewed weeks stay as approved; no guessed night rotation.
    patterns = model('pb.shift.pattern').browse([3,4,6])
    weekdays = {p.id: set(p._pb_slot_map()) for p in patterns}
    days_by_emp = defaultdict(lambda: defaultdict(set))
    for eid in eligible:
        for stamp, conn, machine, code in people[eid]['events']:
            if conn != 1: days_by_emp[eid][date.fromisoformat(stamp[:10])].add(datetime.fromisoformat(stamp))
    old = R.search([('company_id','=',company.id),('employee_id','in',list(eligible)),
                    ('date','>=','2026-09-01'),('date','<=',plan['future_to']),('state','!=','cancelled')])
    by_key = defaultdict(list)
    for r in old: by_key[(r.employee_id.id,r.date)].append(r)
    holidays = env['pb.shift.pattern.engine']._pb_holiday_map(
        model('hr.employee').browse(sorted(eligible)), date(2026,9,1),date.fromisoformat(plan['future_to']))
    jobs = []
    for eid in sorted(eligible):
        p = people[eid]
        pid = p['members'][0]['pattern_id'][0] if p['members'] else 3
        workdays = weekdays[pid]
        d = date(2026,9,1)
        while d <= date.fromisoformat(plan['future_to']):
            points = sorted(days_by_emp[eid].get(d, ()))
            due = d.weekday() in workdays
            if (d < date(2026,11,1) and not points) or (d >= date(2026,11,1) and not due and not points):
                d += timedelta(days=1); continue
            issue = ''
            # Do not treat a midnight checkout, early shift or duplicate taps as
            # evidence for an ordinary day-shift pair. Keep those dates in review.
            low, high = datetime.combine(d,time(5,30)), datetime.combine(d,time(22,30))
            if points and (points[0] < low or points[-1] > high):
                issue = 'Punch outside confirmed day-shift capture window; check overnight/early shift or missing punch.'
            elif len(points)>1 and (points[-1]-points[0]).total_seconds()<120:
                issue = 'Only repeated taps within two minutes; a distinct checkout needs confirmation.'
            existing = by_key.get((eid,d), [])
            if len(existing)>1:
                issue='More than one existing roster row; review without overwriting.'
            kind = 'holiday' if (eid,d.isoformat()) in holidays else 'weekday' if due else 'weekend'
            note = ('Historical review only; excluded from clock payroll. ' if d<date(2026,11,1) else '')
            note += 'Confirmed day shift and approved/punch-supported working week; original punches retained. '
            if issue: note += issue
            jobs.append({'employee':eid,'date':d,'kind':kind,'issue':issue,'note':note,
                         'row_id':existing[0].id if len(existing)==1 else None,
                         'points':len(points),'publish':not issue})
            d += timedelta(days=1)
    if phase == 'sample':
        # Cross months, old/new assignments, weekday/rest-day, one punch/errors.
        chosen=[]; keys=set()
        for j in jobs:
            key=(j['date'].month,j['kind'],bool(j['issue']),min(j['points'],2),j['employee'] in plan['new_week_ids'])
            if key not in keys: chosen.append(j);keys.add(key)
        jobs=chosen
    first = os.environ.get('SUDIMA_POSTING_MONTH')
    if first: jobs=[j for j in jobs if j['date'].strftime('%Y-%m')==first]
    count=Counter()
    for offset in range(0,len(jobs),200):
        batch=jobs[offset:offset+200]
        for j in batch:
            if j['row_id']:
                row=R.browse(j['row_id'])
                assert row.shift_template_id == shift, (row.id,'unexpected shift; review')
                if row.state!='draft':count['already_published']+=1;continue
                assert not row.pb_attendance_id
                row.write({'pb_inferred':False,'pb_evidence':j['note'], 'pb_day_kind':j['kind'], 'note':j['note']})
            else:
                if 'More than one' in j['issue']:
                    receipt['issues'].append([j['employee'],str(j['date']),j['issue']]);continue
                start=zone.localize(datetime.combine(j['date'],time(7,30))).astimezone(pytz.utc).replace(tzinfo=None)
                row=R.create({'employee_id':j['employee'],'company_id':company.id,'date':j['date'],
                    'shift_template_id':shift.id,'start_datetime':start,'end_datetime':start+timedelta(hours=9),
                    'pb_policy_id':policy.id,'pb_day_kind':j['kind'],'pb_evidence':j['note'],'note':j['note']})
                count['created']+=1
            if j['publish']:
                row.action_publish(); count['published']+=1
                if phase=='sample' and j['date']<today:
                    row.action_recalculate()
                    count['attendance']+=bool(row.pb_attendance_id)
                    if row.pb_attendance_id:
                        assert row.pb_attendance_id._pb_policy_valid(row.date)
                        assert row.pb_normal_hours <= 8.000001
            else:
                count['review']+=1;receipt['issues'].append([j['employee'],str(j['date']),j['issue']])
        if apply:
            assert protected()==before
            env.cr.commit()
            (root/('progress-'+phase+'-'+(first or 'all')+suffix+'.json')).write_text(json.dumps(dict(count)))
        print('PROGRESS',offset+len(batch),len(jobs),dict(count),flush=True)
    receipt['counts']=dict(count)

if phase=='calculate':
    month=os.environ['SUDIMA_POSTING_MONTH']
    first=date.fromisoformat(month+'-01')
    last=(first.replace(day=28)+timedelta(days=4)).replace(day=1)
    rows=R.search([('company_id','=',company.id),('employee_id','in',list(eligible)),
      ('state','=','published'),('date','>=',first),('date','<',last),('date','<',today),('pb_attendance_id','=',False)],order='date,id')
    count=Counter()
    for n,row in enumerate(rows):
        try:
            with env.cr.savepoint():
                row.action_recalculate()
                count['attendance' if row.pb_attendance_id else 'needs_review']+=1
        except Exception as exc:
            count['error']+=1;receipt['issues'].append([row.id,str(exc)[:400]])
        if apply and (n+1)%200==0:
            assert protected()==before
            env.cr.commit()
            (root/('progress-calculate-'+month+suffix+'.json')).write_text(json.dumps(dict(count)))
            print('PROGRESS',n+1,len(rows),dict(count),flush=True)
    receipt['counts']=dict(count)

if phase=='connectors':
    for cid in plan['live_connectors']: S.clock_switch_on(cid)
    assert not model('pb.clock.connector').browse(1).publish_punches
    # Cron owns intake batches; all employees already use policy-based pairing.
    env.ref('pb_clock.cron_process_connector')._trigger()
    env.ref('pb_attendance_policy.cron_calculate')._trigger()

if phase == 'closure_note':
    # Owner confirmed the closure during the backfill. Its pay treatment is
    # still pending: record the fact in the existing editable Notes field only.
    # Do not change day kind, worked hours, leave balances, or payroll inputs.
    note = ('Owner confirmed factory closure on 24 November 2026. '
            'Paid/unpaid/holiday treatment awaits confirmation; retain for HR review.')
    rows = R.search([('company_id', '=', company.id), ('employee_id', 'in', list(eligible)),
                     ('date', '=', '2026-11-24'), ('state', '!=', 'cancelled')])
    changed = 0
    for row in rows:
        if note not in (row.note or ''):
            row.write({'note': ((row.note or '').rstrip() + '\n' + note).strip()})
            changed += 1
    receipt['counts'] = {'closure_notes_added': changed, 'rosters': len(rows)}

assert protected()==before, 'Unexpected change to payroll, contracts, allowances or leave'
receipt['protected_tables_unchanged']=list(before)
if apply: env.cr.commit()
else: env.cr.rollback()
(root/('receipt-'+phase+'-'+os.environ.get('SUDIMA_POSTING_MONTH','all')+suffix+('-apply' if apply else '-dry')+'.json')).write_text(json.dumps(receipt,indent=2,default=str))
print('RECEIPT',json.dumps({k:v for k,v in receipt.items() if k!='issues'},default=str),flush=True)
