#!/usr/bin/env node
'use strict';

const fs = require('node:fs');
const path = require('node:path');
const { brandWord, outRoot } = require('./config');
const { caseKeys, loadCase, screenLanguages } = require('./scenarios');

const languages = ['en', 'vi', 'id'];
const destination = path.resolve(__dirname, '../../pb_help_videos/data/catalog.json');

// Only publish stable screen identifiers, never recorder selectors or accounts.
// Workforce declares its tab groups in the client. The drift test compares
// these with the actual tab definitions, including any additions or removals.
const office = {
  'office.run-a-pay-run': {
    learn: ['runpayroll', 'payruns'],
    group: 'Payroll', screen: { tag: 'pb_pay_hub', lens: 'runs' },
    access: { menu: 'pb_payhub.item_pay_run', rule: 'runs' },
  },
  'office.add-an-employee': {
    learn: ['employees'],
    group: 'People', screen: { tag: 'pb_new_hire_studio' },
    access: { menu: 'pb_people_hub.item_people', rule: 'hire' },
  },
  'office.approve-leave': {
    learn: ['wftime'],
    group: 'Workforce', screen: { tag: 'pb_workforce', lens: 'timeoff', tab: 'overview' },
    access: { menu: 'pb_mission.item_workforce', rule: 'leave',
      groups: ['hr_holidays.group_hr_holidays_user', 'hr.group_hr_manager', 'om_hr_payroll.group_hr_payroll_manager'] },
  },
  'office.close-the-time': {
    learn: ['wfclose'],
    group: 'Workforce', screen: { tag: 'pb_workforce', lens: 'close' },
    access: { menu: 'pb_mission.item_workforce', rule: 'close',
      groups: ['hr_attendance.group_hr_attendance_manager', 'om_hr_payroll.group_hr_payroll_manager'] },
  },
  'office.approve-overtime': {
    learn: ['wftime', 'wftoday'],
    group: 'Workforce', screen: { tag: 'pb_workforce', lens: 'overtime' },
    access: { menu: 'pb_mission.item_workforce', rule: 'overtime',
      groups: ['hr_attendance.group_hr_attendance_manager', 'om_hr_payroll.group_hr_payroll_manager'] },
  },
  'office.fix-a-clock-time': {
    learn: ['wftime'],
    group: 'Workforce', screen: { tag: 'pb_workforce', lens: 'time', tab: 'exceptions' },
    access: { menu: 'pb_mission.item_workforce', rule: 'exceptions',
      groups: ['hr_attendance.group_hr_attendance_officer'] },
  },
  'office.plan-shifts': {
    learn: [],
    group: 'Workforce', screen: { tag: 'pb_workforce', lens: 'schedule' },
    access: { menu: 'pb_mission.item_workforce', rule: 'schedule',
      groups: ['hr_attendance.group_hr_attendance_officer'] },
  },
  'office.send-payslips': {
    learn: ['afterrun'],
    group: 'Payroll', screen: { tag: 'pb_pay_hub', lens: 'deliver' },
    access: { menu: 'pb_payhub.item_pay_run', rule: 'delivery' },
  },
  'office.change-pay': {
    learn: ['payreview'],
    group: 'People', screen: { tag: 'pb_contracts' },
    access: { menu: 'pb_people_hub.item_people', rule: 'pay',
      groups: ['hr_contract.group_hr_contract_manager'] },
  },
  'office.record-a-leaver': {
    learn: ['exits'],
    group: 'People', screen: { tag: 'pb_people_hub', lens: 'exits' },
    access: { menu: 'pb_people_hub.item_people', rule: 'exits',
      groups: ['pb_lifecycle.group_lifecycle_manager', 'pb_lifecycle.group_lifecycle_admin', 'base.group_system'] },
  },
  'office.load-pay-data': {
    learn: ['import'],
    group: 'Back office', screen: { tag: 'pb_pay_hub', lens: 'import' },
    access: { menu: 'pb_payhub.item_pay_run', rule: 'inputs' },
  },
  'office.check-a-payslip': {
    learn: ['payslips'],
    group: 'Back office', screen: { tag: 'pb_pay_hub', lens: 'payslips' },
    access: { menu: 'pb_payhub.item_pay_run', rule: 'payslips' },
  },
  'office.compare-with-last-month': {
    learn: ['afterrun'],
    group: 'Back office', screen: { tag: 'pb_pay_hub', lens: 'results' },
    access: { menu: 'pb_payhub.item_pay_run', rule: 'results' },
  },
  'office.send-run-for-approval': {
    learn: ['payruns', 'approvals'],
    group: 'Back office', screen: { tag: 'pb_pay_hub', lens: 'runs' },
    access: { menu: 'pb_payhub.item_pay_run', rule: 'submit' },
  },
  'office.download-the-bank-file': {
    learn: ['afterrun'],
    group: 'Back office', screen: { tag: 'pb_pay_hub', lens: 'deliver' },
    access: { menu: 'pb_payhub.item_pay_run', rule: 'bank' },
  },
  'office.check-final-pay': {
    learn: ['fullfinal'],
    group: 'Back office', screen: { tag: 'pb_pay_hub', lens: 'settle' },
    access: { menu: 'pb_payhub.item_pay_run', rule: 'settle' },
  },
  'office.hold-someones-pay': {
    learn: ['payslips'],
    group: 'Back office', screen: { tag: 'pb_pay_hub', lens: 'payslips' },
    access: { menu: 'pb_payhub.item_pay_run', rule: 'hold' },
  },
  'office.back-pay-and-part-months': {
    learn: ['adjust'],
    group: 'Back office', screen: { tag: 'pb_pay_hub', lens: 'adjust' },
    access: { menu: 'pb_payhub.item_pay_run', rule: 'adjust' },
  },
  'office.pay-a-bonus': {
    learn: ['afterrun'],
    group: 'Back office', screen: { tag: 'pb_pay_hub', lens: 'awards' },
    access: { menu: 'pb_payhub.item_pay_run', rule: 'awards',
      groups: ['pb_comp_ben.group_comp_user', 'pb_comp_ben.group_comp_head'] },
  },
  'office.give-a-loan': {
    learn: [],
    group: 'Back office', screen: { tag: 'pb_pay_hub', lens: 'loans' },
    access: { menu: 'pb_payhub.item_pay_run', rule: 'loans',
      groups: ['pb_hr_payroll_base.group_payroll_base_officer', 'pb_hr_payroll_base.group_payroll_base_manager'] },
  },
  'office.see-who-is-late-today': {
    learn: ['wftoday'],
    group: 'Back office', screen: { tag: 'pb_workforce', lens: 'today' },
    access: { menu: 'pb_mission.item_workforce', rule: 'today',
      groups: ['hr_attendance.group_hr_attendance_officer'] },
  },
  'office.check-hours-and-download': {
    learn: ['wftime'],
    group: 'Back office', screen: { tag: 'pb_workforce', lens: 'time', tab: 'grid' },
    access: { menu: 'pb_mission.item_workforce', rule: 'hours',
      groups: ['hr_attendance.group_hr_attendance_officer'] },
  },
  'office.approve-several-requests': {
    learn: ['approvals'],
    group: 'Back office', screen: { tag: 'pb_workforce', lens: 'approvals' },
    access: { menu: 'pb_mission.item_workforce', rule: 'bulk',
      groups: [] },
  },
  'office.copy-last-weeks-shifts': {
    learn: [],
    group: 'Back office', screen: { tag: 'pb_workforce', lens: 'schedule' },
    access: { menu: 'pb_mission.item_workforce', rule: 'schedule',
      groups: ['hr_attendance.group_hr_attendance_officer'] },
  },
  'office.ask-overtime-for-someone': {
    learn: ['wftime'],
    group: 'Back office', screen: { tag: 'pb_workforce', lens: 'overtime' },
    access: { menu: 'pb_mission.item_workforce', rule: 'request_ot',
      groups: ['hr_attendance.group_hr_attendance_manager', 'om_hr_payroll.group_hr_payroll_manager'] },
  },
  'office.make-a-shift-pattern': {
    learn: [],
    group: 'Back office', screen: { tag: 'pb_workforce', lens: 'patterns' },
    access: { menu: 'pb_mission.item_workforce', rule: 'patterns',
      groups: ['hr_attendance.group_hr_attendance_officer'] },
  },
  'office.reopen-a-locked-week': {
    learn: ['wfclose'],
    group: 'Back office', screen: { tag: 'pb_workforce', lens: 'close' },
    access: { menu: 'pb_mission.item_workforce', rule: 'close',
      groups: ['hr_attendance.group_hr_attendance_manager', 'om_hr_payroll.group_hr_payroll_manager'] },
  },
  'office.upload-a-punch-file': {
    learn: ['wftime'],
    group: 'Back office', screen: { tag: 'pb_workforce', lens: 'time', tab: 'import' },
    access: { menu: 'pb_mission.item_workforce', rule: 'punches',
      groups: ['hr_attendance.group_hr_attendance_officer'] },
  },
  'office.time-clock-stopped': {
    learn: ['wftime'],
    group: 'Back office', screen: { tag: 'pb_workforce', lens: 'time', tab: 'clocks' },
    access: { menu: 'pb_mission.item_workforce', rule: 'resend',
      groups: ['hr_attendance.group_hr_attendance_officer'] },
  },
  'office.match-a-clock-number': {
    learn: ['wftime'],
    group: 'Back office', screen: { tag: 'pb_workforce', lens: 'time', tab: 'clocks' },
    access: { menu: 'pb_mission.item_workforce', rule: 'match_clock',
      groups: ['hr_attendance.group_hr_attendance_officer'] },
  },
  'office.find-someone': {
    learn: ['employees'],
    group: 'Back office', screen: { tag: 'pb_people_hub', lens: 'employees' },
    access: { menu: 'pb_people_hub.item_people', rule: 'find_person',
      groups: ['pb_records.group_records_viewer', 'base.group_system', 'hr.group_hr_user', 'pb_demo.group_payobook_demo'] },
  },
  'office.renew-or-end-a-contract': {
    learn: ['contractends'],
    group: 'Back office', screen: { tag: 'pb_people_hub', lens: 'contracts' },
    access: { menu: 'pb_people_hub.item_people', rule: 'renewal',
      groups: ['pb_lifecycle.group_lifecycle_manager', 'pb_lifecycle.group_lifecycle_admin', 'base.group_system'] },
  },
  'office.decide-a-probation': {
    learn: ['probation'],
    group: 'Back office', screen: { tag: 'pb_people_hub', lens: 'probation' },
    access: { menu: 'pb_people_hub.item_people', rule: 'probation',
      groups: ['pb_lifecycle.group_lifecycle_manager', 'pb_lifecycle.group_lifecycle_admin', 'base.group_system'] },
  },
  'office.promote-or-move-someone': {
    learn: [],
    group: 'Back office', screen: { tag: 'pb_people_hub', lens: 'employees' },
    access: { menu: 'pb_people_hub.item_people', rule: 'promotion',
      groups: ['pb_records.group_records_viewer', 'base.group_system', 'hr.group_hr_user', 'pb_demo.group_payobook_demo'] },
  },
  'office.change-a-manager': {
    learn: ['orgchart'],
    group: 'Back office', screen: { tag: 'pb_people_hub', lens: 'orgchart' },
    access: { menu: 'pb_people_hub.item_people', rule: 'manager',
      groups: ['pb_records.group_records_viewer', 'base.group_system', 'hr.group_hr_user', 'pb_demo.group_payobook_demo'] },
  },
  'office.update-people-from-a-file': {
    learn: ['records'],
    group: 'Back office', screen: { tag: 'pb_people_hub', lens: 'updates' },
    access: { menu: 'pb_people_hub.item_people', rule: 'updates',
      groups: ['pb_records.group_records_viewer', 'hr.group_hr_user', 'pb_hr_payroll_base.group_payroll_base_officer', 'base.group_system'] },
  },
  'office.ask-a-new-starter-for-details': {
    learn: ['joiners'],
    group: 'Back office', screen: { tag: 'pb_people_hub', lens: 'joining' },
    access: { menu: 'pb_people_hub.item_people', rule: 'invite',
      groups: ['base.group_user'] },
  },
  'office.prepare-for-a-joiner': {
    learn: ['joiners'],
    group: 'Back office', screen: { tag: 'pb_people_hub', lens: 'joining' },
    access: { menu: 'pb_people_hub.item_people', rule: 'first_day',
      groups: ['base.group_user'] },
  },
  'office.see-who-reports-to-whom': {
    learn: ['orgchart'],
    group: 'Back office', screen: { tag: 'pb_people_hub', lens: 'orgchart' },
    access: { menu: 'pb_people_hub.item_people', rule: 'chart',
      groups: ['pb_records.group_records_viewer', 'base.group_system', 'hr.group_hr_user', 'pb_demo.group_payobook_demo'] },
  },
  'office.keep-a-document-on-file': {
    learn: ['employees'],
    group: 'Back office', screen: { tag: 'pb_people_hub', lens: 'employees' },
    access: { menu: 'pb_people_hub.item_people', rule: 'document',
      groups: ['pb_records.group_records_viewer', 'base.group_system', 'hr.group_hr_user', 'pb_demo.group_payobook_demo'] },
  },
  'office.open-a-role': {
    learn: ['hiring'], group: 'Back office', screen: { tag: 'pb_hiring_hub', lens: 'roles' },
    access: { menu: 'pb_hiring.item_hiring', rule: 'recruit', groups: ['base.group_user'] },
  },
  'office.add-a-candidate': {
    learn: ['hiringrole'], group: 'Back office', screen: { tag: 'pb_hiring_hub', lens: 'roles' },
    access: { menu: 'pb_hiring.item_hiring', rule: 'add_candidate', groups: ['base.group_user'] },
  },
  'office.move-a-candidate-on': {
    learn: ['hiringrole'], group: 'Back office', screen: { tag: 'pb_hiring_hub', lens: 'applicants' },
    access: { menu: 'pb_hiring.item_hiring', rule: 'move_candidate', groups: ['base.group_user'] },
  },
  'office.arrange-an-interview': {
    learn: ['hiringrole'], group: 'Back office', screen: { tag: 'pb_hiring_hub', lens: 'roles' },
    access: { menu: 'pb_hiring.item_hiring', rule: 'recruit', groups: ['base.group_user'] },
  },
  'office.chase-interview-feedback': {
    learn: ['hiringrole'], group: 'Back office', screen: { tag: 'pb_hiring_hub', lens: 'applicants' },
    access: { menu: 'pb_hiring.item_hiring', rule: 'recruit', groups: ['base.group_user'] },
  },
  'office.send-an-offer': {
    learn: ['hiringrole'], group: 'Back office', screen: { tag: 'pb_hiring_hub', lens: 'roles' },
    access: { menu: 'pb_hiring.item_hiring', rule: 'recruit', groups: ['base.group_user'] },
  },
  'office.turn-a-candidate-down': {
    learn: ['hiringrole'], group: 'Back office', screen: { tag: 'pb_hiring_hub', lens: 'applicants' },
    access: { menu: 'pb_hiring.item_hiring', rule: 'move_candidate', groups: ['base.group_user'] },
  },
  'office.publish-a-role': {
    learn: ['hiring'], group: 'Back office', screen: { tag: 'pb_hiring_hub', lens: 'roles' },
    access: { menu: 'pb_hiring.item_hiring', rule: 'recruit', groups: ['base.group_user'] },
  },
  'office.confirm-someone-joined': {
    learn: ['hiringrole'], group: 'Back office', screen: { tag: 'pb_hiring_hub', lens: 'offers' },
    access: { menu: 'pb_hiring.item_hiring', rule: 'recruit', groups: ['base.group_user'] },
  },
  'office.ask-for-a-hiring-request': {
    learn: ['hiring'], group: 'Back office', screen: { tag: 'pb_hiring_hub', lens: 'roles' },
    access: { menu: 'pb_hiring.item_hiring', rule: 'raise_request', groups: ['base.group_user'] },
  },
  'office.apply-leave-for-someone': leaveTab('overview', 'leave_apply'),
  'office.check-a-leave-balance': leaveTab('balances', 'leave'),
  'office.see-who-is-off': leaveTab('calendar', 'leave'),
  'office.add-leave-days': leaveTab('records', 'leave_days'),
  'office.refuse-a-leave-request': {
    learn: ['approvals'], group: 'Back office', screen: { tag: 'pb_workforce', lens: 'approvals' },
    access: { menu: 'pb_mission.item_workforce', rule: 'leave_refuse', groups: [] },
  },
  'office.download-leave-records': leaveTab('records', 'leave'),
  'office.add-public-holidays': leaveSetup('pb_leave_set_up', 'leave_holiday'),
  'office.change-who-approves-leave': leaveSetup('pb_leave_set_up', 'leave_setup'),
  'office.add-a-kind-of-leave': leaveSetup('pb_leave_set_up', 'leave_setup'),
  'office.set-leave-rules-for-a-group': leaveSetup('pb_leave_policies', 'leave_policy'),
  'office.cancel-approved-leave': leaveTab('balances', 'leave_change'),
  'office.give-someone-access': setup('pb_access_board', 'access_manage', ['access']),
  'office.hand-over-access-while-away': setup('pb_access_board', 'access_cover', ['access']),
  'office.change-a-sign-in': setup('pb_access_board', 'access_manage', ['access']),
  'office.change-who-approves-something': setup('pb_approval_matrix', 'route_setup', ['matrix']),
  'office.update-company-details-and-logo': setup('pb_company_profile', 'company_setup', []),
  'office.set-up-shifts-and-working-weeks': setup('pb_workforce_setup_studio', 'shift_setup', []),
  'office.set-up-a-pay-scheme': setup('pb_formula_studio', 'scheme_setup', ['formula']),
  'office.update-an-insurance-rate': setup('pb_statutory', 'insurance_setup', ['statutory']),
  'office.change-a-letters-wording': setup('pb_doc_studio', 'document_setup', ['docstudio']),
  'office.set-up-the-bank-file': setup('pb_bank_layouts', 'bank_setup', []),
  'office.approve-from-the-inbox': home('approvals', 'inbox', ['approvals']),
  'office.approve-several-from-the-inbox': home('approvals', 'inbox', ['approvals']),
  'office.prepare-a-government-report': compliance('filings', ['govreports'], [
    'pb_hr_payroll_base.group_payroll_base_officer', 'pb_hr_payroll_base.group_payroll_base_manager',
    'pb_hr_govt.group_pb_hr_govt_user']),
  'office.download-the-payroll-report': {
    learn: ['afterrun'], group: 'Back office', screen: { tag: 'pb_pay_hub', lens: 'results' },
    access: { menu: 'pb_payhub.item_pay_run', rule: 'results' },
  },
  'office.build-your-own-report': {
    learn: ['reportbuilder'], group: 'Back office', screen: { tag: 'pb_insights_hub', lens: 'report_builder' },
    access: { menu: 'pb_insights_hub.item_insights', rule: 'report_builder' },
  },
  'office.ask-payai-for-a-report': {
    learn: [], group: 'Back office', screen: { tag: 'payai_chat_full' },
    access: { menu: 'pb_payroll_ai_insights.action_payai_chat_full', rule: 'payai_report',
      groups: ['pb_payroll_ai_insights.group_payai_user'] },
  },
  'office.answer-an-hr-question': home('askhr', 'hr_answer', []),
  'office.send-an-announcement': home('coming_up', 'wall_publish', [], ['pb_hr_comm.group_comm_user']),
  'office.check-an-expense-claim': home('approvals', 'expense_inbox', ['approvals']),
  'office.see-who-changed-something': compliance('audit', ['compliancemore'],
    ['om_hr_payroll.group_hr_payroll_manager', 'base.group_system']),
};

function home(lens, rule, learn, groups = ['base.group_user']) {
  return { learn, group: 'Back office', screen: { tag: 'pb_home_hub', lens },
    access: { menu: 'pb_home_hub.item_home', rule, groups } };
}

function compliance(lens, learn, groups) {
  return { learn, group: 'Back office', screen: { tag: 'pb_compliance_hub', lens },
    access: { menu: 'pb_compliance_hub.item_compliance', rule: lens, groups } };
}

function setup(tag, rule, learn) {
  // Search opens these actions directly, even when the Settings cog is hidden.
  const [menu, ...groups] = {
    pb_access_board: ['biz_access.action_pb_access_board', 'base.group_user'],
    pb_approval_matrix: ['pb_approval_config.action_pb_approval_matrix', 'biz_approval_workflow.group_approval_config',
      'biz_approval_workflow.group_approval_publish', 'biz_approval_workflow.group_approval_admin', 'base.group_system'],
    pb_company_profile: ['pb_settings.action_pb_company_profile', 'pb_settings.group_company_editor', 'base.group_system'],
    pb_workforce_setup_studio: ['pb_workforce_setup.action_setup_studio', 'hr_attendance.group_hr_attendance_officer'],
    pb_formula_studio: ['pb_formula_studio.action_pb_formula_studio', 'pb_hr_payroll_formula.group_formula_manager',
      'pb_hr_payroll_formula.group_formula_user'],
    pb_statutory: ['pb_statutory.action_pb_statutory', 'pb_hr_payroll_base.group_payroll_base_user',
      'pb_hr_payroll_base.group_payroll_base_manager'],
    // Document Studio checks template write access, including grants from optional apps.
    pb_doc_studio: ['pb_doc_studio.action_pb_doc_studio', 'base.group_user'],
    pb_bank_layouts: ['pb_pay_delivery.action_pb_bank_layouts', 'om_hr_payroll.group_hr_payroll_manager', 'base.group_system'],
  }[tag];
  return { learn, group: 'Back office', screen: { tag }, access: { menu, rule, groups } };
}

function leaveTab(tab, rule) {
  return { learn: ['wftime'], group: 'Back office', screen: { tag: 'pb_workforce', lens: 'timeoff', tab },
    access: { menu: 'pb_mission.item_workforce', rule,
      groups: ['hr_holidays.group_hr_holidays_user', 'hr.group_hr_manager', 'om_hr_payroll.group_hr_payroll_manager'] } };
}

function leaveSetup(tag, rule) {
  return { learn: [], group: 'Back office', screen: { tag },
    access: { menu: 'pb_mission.item_workforce', rule,
      groups: ['hr_holidays.group_hr_holidays_manager', 'hr.group_hr_manager', 'base.group_system'] } };
}

const n4 = Object.keys(office).filter(key => loadCase(key).meta.set === 6);

const b1 = Object.keys(office).filter(key => loadCase(key).meta.set === 7);
const b2 = Object.keys(office).filter(key => loadCase(key).meta.set === 8);
const b3 = Object.keys(office).filter(key => loadCase(key).meta.set === 9);
const b4 = Object.keys(office).filter(key => loadCase(key).meta.set === 10);
const b5 = Object.keys(office).filter(key => loadCase(key).meta.set === 11);
const b6 = Object.keys(office).filter(key => loadCase(key).meta.set === 12);
const b7 = Object.keys(office).filter(key => loadCase(key).meta.set === 13);
const checkedOffice = new Set([...n4, ...b1, ...b2, ...b3, ...b4, ...b5, ...b6, ...b7]);

// This is also the priority for each page's "Show me how" button. Add new
// employee guides here deliberately instead of falling back to filename order.
const guideOrder = [
  'start.sign-in-and-home',
  'start.put-on-your-phone',
  'leave.ask-for-days-off',
  'leave.see-days-left',
  'leave.ask-for-half-a-day',
  'leave.add-a-document',
  'leave.see-where-your-request-is',
  'leave.withdraw-a-request',
  'leave.holidays-and-who-is-away',
  'pay.open-your-payslip',
  'pay.understand-your-payslip',
  'pay.see-your-tax',
  'time.clock-in-and-out',
  'time.see-and-confirm-shifts',
  'time.read-your-timesheet',
  'time.fix-a-clock-time',
  'time.ask-for-overtime',
  'answers.see-your-requests',
  'answers.ask-hr',
  'answers.read-policies',
  ...Object.keys(office),
];

// Read current case text and parking decisions even when the recording
// predates a wording change. Never export login or run data.
function guideCases() {
  const keys = new Set(caseKeys());
  const rows = JSON.parse(fs.readFileSync(path.join(outRoot, 'catalog.json'), 'utf8'));
  const cases = [];
  for (const row of rows) {
    const { key } = row;
    if (row.parked || !['employee', 'office'].includes(row.role) || !keys.has(key)) continue;
    if (!/^[a-z0-9-]+(?:\.[a-z0-9-]+)+$/.test(key)) throw new Error('Invalid video key');
    const { meta } = loadCase(key);
    if (meta.parked || meta.role !== row.role) continue;
    if (meta.role === 'office') {
      if (!office[key] || meta.shape !== 'wide') throw new Error(`Check the office screen for ${key}`);
    } else if (!['phone', 'tall'].includes(meta.shape || row.shape || 'phone')) continue;
    keys.delete(key);
    cases.push({ meta, langs: row.langs });
  }
  return cases;
}

// Both exports must describe the same files. Never infer a successful voice
// from an MP4 left by an older run or publish the silent master.
function recording(key, screen, info) {
  const dir = path.join(outRoot, key, screen);
  const result = { voices: [], captions: [], files: [] };
  const listed = (items, lang) => Array.isArray(items) ? items.includes(lang) : !!items?.[lang];
  if (info?.passed === true) {
    for (const folder of [path.join(outRoot, key), dir]) {
      if (!fs.lstatSync(folder).isDirectory()) throw new Error('Check the recording folder.');
    }
    const run = JSON.parse(fs.readFileSync(path.join(dir, 'run.json'), 'utf8'));
    if (run.key !== key || run.lang !== screen || run.passed !== true ||
        run.recordedAt !== info.recordedAt || run.brandHits?.length) {
      throw new Error(`Check the run and refresh the catalogue for ${key}/${screen}.`);
    }
    if (checkedOffice.has(key) && (run.unchecked?.length || run.seconds !== info.seconds ||
        !Array.isArray(run.chapters) || !run.chapters.every(c => languages.every(code => c.title?.[code]?.trim())) ||
        brandWord.test(JSON.stringify(run.chapters)) ||
        !(run.seconds >= 60 && run.seconds <= 120) || !(run.chapters?.length >= 3 && run.chapters.length <= 6))) {
      throw new Error('Check the duration, chapters and assertions for ' + key + '/' + screen);
    }
    if (run.unchecked?.length) console.warn(`${key}/${screen} has unchecked steps. Review before publishing.`);
    for (const lang of languages) {
      for (const [kind, ext] of [['voices', 'mp4'], ['captions', 'vtt']]) {
        if (!listed(info[kind], lang) || !listed(run[kind], lang)) continue;
        if (kind === 'voices') {
          const voice = run.voices[lang];
          if (!voice.name || voice.overruns?.length) continue;
          if (info.voices[lang]?.name && info.voices[lang].name !== voice.name) {
            throw new Error(`Refresh the voice list for ${key}/${screen}.`);
          }
        }
        const name = `${screen}.${lang}.${ext}`;
        const source = path.join(dir, `${key}.${name}`);
        const stat = fs.lstatSync(source, { throwIfNoEntry: false });
        if (!stat?.isFile() || !stat.size) continue;
        if (ext === 'vtt') {
          const text = fs.readFileSync(source, 'utf8');
          if (!text.startsWith('WEBVTT') || brandWord.test(text)) {
            throw new Error(`Check captions for ${key}/${screen}/${lang}.`);
          }
        }
        result[kind].push(lang);
        result.files.push({ source, name });
      }
    }
  }
  if ((screen === 'en' || (screen === 'vi' && checkedOffice.has(key)) || b4.includes(key)) && (result.voices.length !== languages.length || result.captions.length !== languages.length)) {
    throw new Error(`${screen === 'en' ? 'English' : screen === 'vi' ? 'Vietnamese' : 'Indonesian'} screens need all three voices and all three caption files for ${key}.`);
  }
  // A caption file on its own has no matching picture to play.
  return result.voices.length ? result : { voices: [], captions: [], files: [] };
}

function buildCatalog(files = [], cases = guideCases()) {
  // A fresh scan lists all cases, including ones with no recording yet.
  const active = cases.filter(({ meta, langs }) => !checkedOffice.has(meta.key) || Object.keys(langs).length);
  return active.map(({ meta, langs }) => {
    const { key, group, role, pages } = meta;
    if (role === 'employee' && (!group || !pages?.length || !pages.every(p => /^\/my(?:\/[a-z0-9_-]+)*$/.test(p)))) {
      throw new Error(`Check the group and pages for ${key}`);
    }
    const order = guideOrder.indexOf(key) + 1;
    if (!order) throw new Error(`Choose a place for ${key} in guideOrder.`);
    const entry = role === 'office'
      ? { key, order, role, shape: 'wide', ...office[key], langs: {} }
      : { key, order, group, role, shape: 'tall', pages: [...pages], langs: {} };
    const screens = screenLanguages(meta);
    // The Home tour ends by showing where to find other pages under More.
    if (key === 'start.sign-in-and-home' && !pages.includes('/my/more')) entry.pages.push('/my/more');
    for (const lang of languages) {
      const title = meta.title?.[lang];
      const phrases = meta.ask?.[lang];
      if (typeof title !== 'string' || !title.trim() || !Array.isArray(phrases) ||
          !phrases.length || phrases.some(p => typeof p !== 'string' || !p.trim())) {
        throw new Error(`Missing title or search phrases for ${key}/${lang}`);
      }
      const picture = screens.includes(lang) ? lang : 'en';
      const length = langs[picture]?.seconds ?? langs.en?.seconds;
      if (!Number.isFinite(length) || length <= 0) throw new Error(`Missing duration for ${key}/${lang}`);
      const media = recording(key, lang, screens.includes(lang) ? langs[lang] : null);
      for (const file of media.files) files.push({ key, ...file });
      const { voices, captions } = media;
      entry.langs[lang] = {
        title, seconds: Math.max(1, Math.round(length)), phrases, voices, captions,
      };
    }
    if (brandWord.test(JSON.stringify(entry))) throw new Error('Check the wording in the video catalogue');
    return entry;
  }).sort((a, b) => a.order - b.order);
}

// A lesson-only update needs no private recording directory. Preserve published
// media details verbatim and refuse to change screens or access in this mode.
function refreshLessons(rows) {
  const assert = require('node:assert/strict');
  return rows.map(row => {
    if (row.role !== 'office') return row;
    const { learn, ...screen } = office[row.key];
    const { key, order, role, shape, langs, learn: previous, ...published } = row;
    assert.deepEqual(screen, published);
    return { key, order, role, shape, ...office[key], langs };
  });
}

// Prepare searchable metadata without claiming that a picture or track exists.
// After recording, validate the entire set before replacing any of these rows.
function mergeBatch(keys, rows, prepare, files = []) {
  const existing = rows.filter(row => !keys.includes(row.key));
  const ready = prepare ? [] : buildCatalog(files, guideCases().filter(({ meta }) => keys.includes(meta.key)));
  for (const key of keys) {
    const published = (prepare ? rows : ready).find(row => row.key === key);
    if (!prepare && !published) throw new Error('Missing recordings for ' + key);
    if (published?.langs.en.seconds) {
      existing.push(published);
      continue;
    }
    const { meta } = loadCase(key);
    const langs = Object.fromEntries(languages.map(code => [code, {
      title: meta.title[code], seconds: null, phrases: meta.ask[code], voices: [], captions: [],
    }]));
    if (brandWord.test(JSON.stringify(langs))) throw new Error('Check the wording in the video catalogue');
    existing.push({ key, order: guideOrder.indexOf(key) + 1, role: 'office', shape: 'wide', ...office[key], langs });
  }
  return existing.sort((a, b) => a.order - b.order);
}

const mergeN4 = (...args) => mergeBatch(n4, ...args);
const mergeB7 = (...args) => mergeBatch(b7, ...args);
const mergeB6 = (...args) => mergeBatch(b6, ...args);
const mergeB5 = (...args) => mergeBatch(b5, ...args);
const mergeB4 = (...args) => mergeBatch(b4, ...args);
const mergeB3 = (...args) => mergeBatch(b3, ...args);
const mergeB2 = (...args) => mergeBatch(b2, ...args);
const mergeB1 = (...args) => mergeBatch(b1, ...args);

if (require.main === module) {
  const mode = process.argv[2];
  const read = () => JSON.parse(fs.readFileSync(destination, 'utf8'));
  const catalog = mode === '--lessons-only' ? refreshLessons(read())
    : ['--prepare-b7', '--b7-only'].includes(mode) ? mergeB7(read(), mode === '--prepare-b7')
    : ['--prepare-b6', '--b6-only'].includes(mode) ? mergeB6(read(), mode === '--prepare-b6')
    : ['--prepare-b5', '--b5-only'].includes(mode) ? mergeB5(read(), mode === '--prepare-b5')
    : ['--prepare-b4', '--b4-only'].includes(mode) ? mergeB4(read(), mode === '--prepare-b4')
    : ['--prepare-b3', '--b3-only'].includes(mode) ? mergeB3(read(), mode === '--prepare-b3')
    : ['--prepare-b2', '--b2-only'].includes(mode) ? mergeB2(read(), mode === '--prepare-b2')
    : ['--prepare-b1', '--b1-only'].includes(mode) ? mergeB1(read(), mode === '--prepare-b1')
    : ['--prepare-n4', '--n4-only'].includes(mode) ? mergeN4(read(), mode === '--prepare-n4') : buildCatalog();
  if (!catalog.length) throw new Error('No videos found. Check out/catalog.json first.');
  fs.mkdirSync(path.dirname(destination), { recursive: true });
  fs.writeFileSync(destination, JSON.stringify(catalog, null, 2) + '\n');
  console.log(`Wrote ${catalog.length} videos to pb_help_videos/data/catalog.json`);
}

module.exports = { guideCases, languages, recording, buildCatalog, mergeN4, mergeB1, mergeB2, mergeB3, mergeB4, mergeB5, mergeB6, mergeB7 };
