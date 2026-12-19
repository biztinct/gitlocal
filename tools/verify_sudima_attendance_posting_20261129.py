"""Read-only verification of the authorized Sudima attendance backfill."""
import json
from collections import Counter
from pathlib import Path

assert env.cr.dbname == 'sudima'
root = Path('/odoo/backups/sudima-posting-20261129')
plan = json.loads((root / 'posting-plan.json').read_text())
company = env['res.company'].search([('name', '=', 'Sudima Panels Vietnam')])
R = env['hr.shift.planning'].sudo()
A = env['hr.attendance'].sudo()
out = {}
env.cr.execute("""SELECT to_char(date,'YYYY-MM'),state,count(*),
 count(pb_attendance_id),count(DISTINCT employee_id),
 round(sum(pb_normal_hours)::numeric,2),round(sum(pb_overtime_hours)::numeric,2)
 FROM hr_shift_planning WHERE company_id=%s AND date>='2026-09-01'
 AND date<'2027-01-01' GROUP BY 1,2 ORDER BY 1,2""", [company.id])
out['rosters'] = env.cr.fetchall()
env.cr.execute("""SELECT to_char(pb_policy_work_day,'YYYY-MM'),count(*),count(DISTINCT employee_id)
 FROM hr_attendance WHERE pb_policy_roster_id IS NOT NULL GROUP BY 1 ORDER BY 1""")
out['attendance'] = env.cr.fetchall()
env.cr.execute("""SELECT to_char(date,'YYYY-MM'),pb_calculation_status,count(*) FROM hr_shift_planning
 WHERE company_id=%s AND state='published' AND date>='2026-09-01' AND date<'2026-11-29'
 AND pb_attendance_id IS NULL GROUP BY 1,2 ORDER BY 1,count(*) DESC""", [company.id])
out['uncalculated'] = env.cr.fetchall()
env.cr.execute("""SELECT connector_id,state,count(*) FROM pb_clock_connector_event GROUP BY 1,2 ORDER BY 1,2""")
out['source_states'] = env.cr.fetchall()
env.cr.execute("""SELECT date_trunc('month',date),state,count(*) FROM hr_overtime_request
 WHERE pb_policy_roster_id IS NOT NULL GROUP BY 1,2 ORDER BY 1,2""")
out['overtime'] = env.cr.fetchall()
env.cr.execute("""SELECT employee_id,pb_policy_work_day,count(*) FROM hr_attendance
 WHERE pb_policy_roster_id IS NOT NULL GROUP BY 1,2 HAVING count(*)>1""")
assert not env.cr.fetchall(), 'Duplicate calculated employee/day attendance'
all_rows = A.search([('pb_policy_roster_id', '!=', False)])
for a in all_rows:
    p = a._pb_policy_values()
    assert a.employee_id == a.pb_policy_roster_id.employee_id
    assert p['normal_hours'] >= 0 and p['overtime_hours'] >= 0
    assert abs(p['normal_hours'] - a.pb_policy_roster_id.pb_normal_hours) < .000001
    assert abs(p['overtime_hours'] - a.pb_policy_roster_id.pb_overtime_hours) < .000001
out['stored_proofs_checked'] = len(all_rows)
samples = []
seen = Counter()
for a in all_rows.sorted(lambda a: (a.pb_policy_work_day, a.id)):
    p = a._pb_policy_values()
    key = (str(a.pb_policy_work_day)[:7], p['category'], bool(p['overtime_hours']), bool(p['penalty_hours']))
    if seen[key] >= 2:
        continue
    seen[key] += 1
    assert a._pb_policy_valid(a.pb_policy_work_day), (a.id, 'Live proof mismatch')
    assert abs(env['hr.attendance.weekentry']._att_hours(a) - p['normal_hours']) < .000001
    samples.append({'attendance_id': a.id, 'roster_id': a.pb_policy_roster_id.id,
        'employee_id': a.employee_id.id, 'code': a.employee_id.pb_clock_code,
        'name': a.employee_id.name, 'date': str(a.pb_policy_work_day), 'proof': p})
out['samples'] = samples
grid_checks = []
grid_samples = A.browse([s['attendance_id'] for s in samples])
grid_samples |= A.search([('pb_policy_roster_id', '!=', False),
    ('employee_id', '=', 6398), ('pb_policy_work_day', '=', '2026-11-07')])
for a in grid_samples:
    grid = env['hr.attendance.weekentry'].with_company(company).get_week_entries(
        str(a.pb_policy_work_day), a.employee_id.department_id.id, a.employee_id.name)
    row = next(r for r in grid['rows'] if r['id'] == a.employee_id.id)
    cell = row['cells'][str(a.pb_policy_work_day)]['measures']
    assert abs(cell['reg']['value'] - round(a._pb_policy_values()['normal_hours'], 2)) < .000001
    requests = env['hr.overtime.request'].search([('pb_policy_roster_id', '=', a.pb_policy_roster_id.id)])
    for req in requests:
        measure = cell[req.overtime_type]
        assert measure['request_id'] == req.id
        assert not measure['editable']
        assert measure['value'] == round(req.actual_hours or req.approved_hours or 0., 2)
    grid_checks.append({'attendance_id': a.id, 'overtime_requests': len(requests)})
out['grid_checks'] = grid_checks
scheme = env['hr.formula.config'].browse(7844)
out['payroll_modes'] = {m: scheme._pb_clock_mode(m+'-01',m+'-28') for m in ('2026-09','2026-10','2026-11')}
assert out['payroll_modes'] == {'2026-09':'before','2026-10':'before','2026-11':'clock'}
assert not env['pb.clock.connector'].browse(1).publish_punches
assert all(env['pb.clock.connector'].browse(plan['live_connectors']).mapped('publish_punches'))
env.cr.execute("""SELECT count(*) FROM pb_clock_connector_event e WHERE e.connector_id=1
 AND NOT EXISTS (SELECT 1 FROM pb_clock_connector_event live
 WHERE live.connector_id=ANY(%s) AND live.company_id=e.company_id
 AND live.user_code=e.user_code AND live.punch_local=e.punch_local
 AND live.state IN ('ready','posted','duplicate'))""", [plan['live_connectors']])
out['test_events_without_client_equivalent'] = env.cr.fetchone()[0]
assert out['test_events_without_client_equivalent'] == 0
emps = env['hr.employee'].search([('company_id', '=', company.id)])
members = env['pb.shift.pattern.member'].search([('employee_id','in',emps.ids),('pattern_id.active','=',True)])
out['employees'] = len(emps)
out['with_week'] = len(members.employee_id)
out['missing_week'] = len(emps - members.employee_id)
current = json.loads((root/'audit.json').read_text())['employees']
current_ids = [e['id'] for e in current if e['source_status'] in ('Worker','Manager')]
out['current_missing_week'] = len(env['hr.employee'].browse(current_ids) - members.employee_id)
out['readiness'] = env['pb.clock.payroll'].readiness(scheme, env['hr.employee'].browse(current_ids), '2026-11-01','2026-11-30')
env.cr.rollback()
(root/'verification.json').write_text(json.dumps(out, indent=2, default=str, ensure_ascii=False))
print(json.dumps({k:v for k,v in out.items() if k not in ('samples','readiness')}, default=str))
print('SAMPLE_PROOFS',len(samples))
print('READINESS',json.dumps({k:v for k,v in out['readiness'].items() if k!='groups'},default=str))
print('BLOCKERS',[(g['label'],g['count']) for g in out['readiness'].get('groups',[])])
