// Run every cue against invented replies. No browser, accounts, speech or server.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const { loadCase, caseKeys, screenLanguages } = require('../scenarios');
const { screenWords, minimumMs } = require('../captions');
const { cueDuration } = require('../office-cue');
const { payRunName } = require('../pay-story');
const { officeStorage } = require('../office');
const { people } = require('../cases/common');
const rows = require('../../../pb_help_videos/data/catalog.json').filter(r => r.order >= 92 && r.order <= 101);
const read = file => fs.readFileSync(path.resolve(__dirname, '..', file), 'utf8');

test('Across areas uses its own two snapshots and a complete script for every entry', () => {
  const names = read('record-b7.sh').split('for name in ')[1].split('\ndo')[0].match(/[a-z]+(?:-[a-z]+)+/g);
  assert.deepEqual(names.map(n => 'office.' + n), rows.map(row => row.key));
  assert.equal(caseKeys().filter(key => loadCase(key).meta.set === 13).length, 10);
  assert.match(read('reset.sh'), /--b7-main\)[^]*?snapshot=hv_b7_main ;;/);
  assert.match(read('seed/b7.sh'), /save_twice "hv_b7_main\$suffix"/);
  assert.match(read('seed/b7.sh'), /--max-cron-threads=0[^]*--smtp=127.0.0.1 --smtp-port=1/);
  for (const row of rows) {
    const { meta } = loadCase(row.key);
    assert.deepEqual([meta.set, meta.role, meta.shape, meta.variant, meta.login, meta.pages[0]],
      [13, 'office', 'wide', 'main', people.hr.login, '/bizapp/action-' + row.screen.tag]);
    assert.deepEqual(screenLanguages(meta), ['en', 'vi']);
    assert.deepEqual(screenLanguages(meta, 'id'), []);
    assert.equal(meta.hub?.lens, row.screen.lens);
    assert.doesNotMatch(read('cases/' + row.key + '.js'), /waitForTimeout|odoo|\/Users\//i);
  }
});

test('B7 preloads the real Learn keys for each hub, task and the separate filing form', () => {
  const { screens } = JSON.parse(read('../../pb_learn/static/content/learn_content.json'));
  for (const row of rows) {
    const { meta } = loadCase(row.key);
    const storage = officeStorage('http://127.0.0.1:8169', null, meta).origins[0].localStorage;
    const seen = JSON.parse(storage.find(x => x.name === 'pbLearnSeenScreens').value);
    const { tag, lens } = row.screen;
    const places = [tag + ':' + lens, 'pb_home_hub:pulse'];
    const required = screens.filter(s => s.hub?.tag === tag || s.places?.some(p => places.includes(p))
      || (lens === 'filings' && s.action_tags === 'pb_filing_flow'));
    if (lens === 'filings') assert.ok(required.some(s => s.key === 'filing_flow'));
    if (lens === 'coming_up') assert.ok(required.some(s => s.key === 'peoplemore'));
    for (const s of required) assert.ok(seen.includes(s.key), row.key + ' needs ' + s.key);
  }
  assert.ok(read('office.js').includes("'.lrn-hmoment'"));
});

test('Results waits for the exact current run title in either screen language', () => {
  const { meta } = loadCase('office.download-the-payroll-report');
  assert.deepEqual(meta.ready.split(', '), ['en', 'vi'].map(lang =>
    '.pbp-card-name:text-is("' + payRunName(lang) + '")'));
});

async function play(t, row, lang, stale, wrongSelection = false) {
  const { meta, run } = loadCase(row.key);
  const warm = meta.prepareNarration().map(line => screenWords(line, lang));
  const names = meta.prepareNarration().flatMap(line => line.en.match(/\{ui:([^}]+)\}/)?.[1] || [])
    .filter((_, i) => i % 2 === (lang === 'vi' ? 1 : 0));
  let audienceHidden = false, entered, clock = 0, checks = 0, last, id = 0, message, subject;
  const chapters = [], lines = [], fields = new Map();
  const claim = row.access.rule === 'expense_inbox';
  const bytes = Buffer.from('PK-practice');
  const report = { ok: true, report_id: 88, title: 'Example' };
  const actor = { name: 'Hoa Pham' };
  const event = { old: 'Sales representative', new: 'Senior sales representative', actor,
    employee: { name: 'Lan Nguyen' }, stamp_display: '09:15' };
  const approved = { mine: false, state: 'pending', decisions: [{ action: 'approve', who: actor.name }],
    steps: [{ status: 'done' }, { status: 'active' }] };
  const returned = () => ({ state: 'returned', decisions: [{ action: 'return', reason: entered, who: actor.name }] });
  const reviewed = [];
  function locator(selector) {
    return {
      selector,
      locator: sub => locator(selector + ' ' + sub), first() { return this; }, last() { return this; },
      nth(n) { return locator(selector + n); },
      filter({ hasText, has }) {
        if (selector === '.pbp-card') assert.equal(has?.selector, '.pbp-card-name:text-is("' + payRunName(lang) + '")');
        if (selector.endsWith('.pbam-reqt')) assert.ok(['Hue', 'Hanoi'].includes(hasText));
        if (selector.endsWith('.pbam-reqs2')) assert.equal(hasText, 'Minh Tran');
        return this;
      },
      getByText() { return this; },
      async elementHandle() {
        return { async waitForElementState(state) {
          assert.equal(state, 'hidden');
          audienceHidden = true;
        } };
      },
      hover() {}, waitFor() {}, scrollIntoViewIfNeeded() {}, blur() {}, click() {}, press() {}, isVisible: () => !(stale && checks),
      isChecked: () => true, evaluate: () => 0,
      evaluateAll: fn => selector === '.pbam-req--sel'
        ? fn([wrongSelection ? '4' : '2', '1'].map(deskId => ({ dataset: { deskId } })))
        : fn([{ value: '2027-02-01' }, { value: '2027-02-28' }]),
      getAttribute: key => key === 'data-desk-id' ? String(++id) : key === 'data-id' ? '4' : key === 'aria-selected' && lang === 'vi' ? 'false' : 'true',
      count: () => selector.includes('req--sel') ? 2 : 0,
      selectOption() {},
      fill(value) {
        fields.set(selector, value);
        entered = value;
        if (selector.includes('maxlength')) subject = value;
        if (selector.includes('note-in')) message = value;
      },
      inputValue: () => fields.get(selector) || (selector.includes('gov-period') ? '2027-03'
        : selector.includes('pbrb-editor select') ? 'contains' : ''),
      innerText: () => selector.includes('pbf-tab-l') ? (lang === 'vi' ? 'Phê duyệt của tôi' : 'My approvals')
        : selector.includes('ancestor::tr') ? 'Sales 3'
        : selector.includes('pbr-totals') ? (stale ? '53,000,000' : '54,000,000')
        : selector.includes('pbam-detail') ? '150,000' : selector.includes('option:checked') ? 'DEMO Sunrise Trading'
        : selector.includes('event__time') ? '09:15' : selector.includes('empchip') ? 'Lan Nguyen' : 'Example',
    };
  }
  const page = {
    locator,
    async waitForResponse(predicate) {
      const response = { url: () => 'http://127.0.0.1/my/wall/save',
        request: () => ({ postDataJSON: () => ({ params: { publish: true } }) }),
        json: () => ({ result: { id: 1, state: 'sent' } }) };
      assert.ok(predicate(response));
      return response;
    },
    async waitForEvent(type) {
      assert.equal(type, 'download');
      const folder = fs.mkdtempSync(path.join(os.tmpdir(), 'b7-sheet-'));
      t.after(() => fs.rmSync(folder, { force: true, recursive: true }));
      const file = path.join(folder, 'demo.xlsx');
      fs.writeFileSync(file, bytes);
      return { suggestedFilename: () => 'demo.xlsx', failure: () => null, path: () => file, delete: () => fs.unlinkSync(file) };
    },
  };
  const office = {
    lang, page, context: { allowed_company_ids: [7] }, settle() {},
    labels(target) {
      if (names[0] === 'My reports' || names[0] === 'Báo cáo của tôi') {
        assert.match(target.selector, /\.par-page > \.par-controls > button\.payai-btn--ghost\[aria-expanded\]$/);
      }
      return { [lang]: names.shift() };
    },
    async call(model, method, args) {
      if (method === 'rpc_is_report') return true;
      if (method === 'get_request') return row.key.endsWith('approve-from-the-inbox') ? returned() : approved;
      if (method === 'open_report') return { ok: true, report: { name: entered, shared: false },
        spec: { columns: ['name', 'department'], filters: [{ key: 'name', op: 'contains', value: 'Lan' }] } };
      if (model === 'pb.ask.hr.ticket') return [{ state: 'closed', closed_by: 'hr', last_public_by: 'hr' }];
      if (model === 'pb.hr.comm.post') return [{ state: 'sent', subject, wall_only: true, to_email: false,
        company_id: [7], audience_kind: 'everyone' }];
      assert.equal(model, 'biz.approval.request');
      return [{ res_model: claim || args[0][0] === 3 ? 'pb.expense.claim' : 'pb.business.trip', state: 'pending' }];
    },
    async action(model, method, click, match) {
      await click();
      const params = {
        decide: [1, 'first', claim ? 'approve' : 'return', entered],
        scope: ['VN', 'bhxhdstk01'], generate: [9, 'VN', 'bhxhdstk01',
          { date_from: '2027-02-01', date_to: '2027-02-28' }], export_grid: [21],
        act: ['close', { tell: true, ids: [4], note: message }], save_report: [entered, { subject: 'people' }, false],
        bulk_summary: [[2, 1]], decide_many: [[2, 1]], rpc_ask: [entered], rpc_open: [88], get_stream: [{ text: entered }],
      };
      if (match) assert.ok(match(params[method]), method);
      const answers = {
        decide: claim ? approved : returned(), bulk_summary: { count: 2, confirm: 0 },
        decide_many: { done: 2, failed: 0, results: [{ id: 1 }, { id: 2 }] },
        scope: { wizard_id: 9 }, generate: { pending: true, reference: 'Practice 123', artifacts: [] },
        get_grid: { run: { id: 21, name: payRunName(lang) }, row_count: 3, columns: [{ code: 'BASIC' }], totals: { BASIC: 54000000 } },
        export_grid: { ok: true, file_b64: bytes.toString('base64') }, act: { done: 1, skipped: 0 },
        rpc_ask: report, rpc_mine: [report, { report_id: 87 }], rpc_open: report,
        save_report: { id: 50 }, get_stream: { rows: [event] },
      };
      assert.ok(answers[method], method);
      return answers[method];
    },
  };
  const kit = {
    hold(ms) { assert.equal(ms, 900); },
    office, page, lang, moveOfficePointer: () => ({ x: 2, y: 2 }),
    step(line, { chapter }) {
      const title = screenWords(line, lang);
      assert.ok(warm.some(words => JSON.stringify(words) === JSON.stringify(title)), JSON.stringify(title));
      assert.doesNotMatch(JSON.stringify([title, chapter]), /odoo|undefined|@|\{ui:/i);
      if (chapter) chapters.push(screenWords(chapter, lang));
      lines.push(title);
      clock += cueDuration(false, lines.length, clock, minimumMs(title, lang), meta.readingFloor);
    },
    tap(target) {
      if (target.selector.includes('pbam-pick-in')) assert.ok(target.selector.endsWith('input.pbam-pick-in:enabled'));
      last = 'tap';
    },
    highlight(target) { reviewed.push(target.selector); last = 'show'; },
    async check(description, verify) {
      checks++;
      assert.equal(last, 'show');
      if (stale) {
        approved.decisions = [];
        if (row.key.endsWith('approve-from-the-inbox')) office.call = () => ({ state: 'pending' });
        if (row.access.rule === 'wall_publish') subject = 'Different announcement';
        if (row.access.rule === 'hr_answer') office.call = () => [{ state: 'new' }];
        if (row.access.rule === 'report_builder') entered = 'Other report';
        if (row.access.rule === 'audit') event.stamp_display = '';
      }
      assert.ok(await verify(), description);
    },
  };
  await run(kit);
  if (row.access.rule === 'wall_publish') assert.ok(audienceHidden);
  if (row.access.rule === 'inbox') {
    const pair = ['.pbam-req.is-mine .pbam-reqt', '.pbam-req.is-mine .pbam-reqs2'];
    const expected = row.key.includes('several') ? pair.concat(pair) : pair;
    assert.deepEqual(reviewed.slice(0, expected.length), expected);
  }
  assert.equal(checks, 1);
  assert.equal(names.length, 0);
  assert.ok(chapters.length >= 3 && chapters.length <= 6);
  assert.ok(clock >= 60000 && clock <= 120000);
  return lines.length;
}

test('a leave request in place of one of the two trips stops the recording before approval', async t => {
  const row = rows.find(r => r.key === 'office.approve-several-from-the-inbox');
  await assert.rejects(play(t, row, 'en', false, true), /Select only the Hue and Hanoi trips/);
});

for (const row of rows) test(row.key + ' checks the final screen in both languages', async t => {
  assert.equal(await play(t, row, 'en'), await play(t, row, 'vi'));
  await assert.rejects(play(t, row, 'vi', true), assert.AssertionError);
});

test('Filings carries the selected month into the form and submission, then respects edits and direct entry', async () => {
  let opened, start, submitted, snapshot, memory;
  const defaults = { date_from: '2027-01-01', date_to: '2027-01-31' };
  const key = 'bhxhdstk01';
  const orm = {
    async call(model, method, args) {
      if (method === 'get_govt_reports_data') return { country_code: 'VN', wizard_model: 'practice', period: { month: '2027-01' } };
      assert.equal(model, 'pb.filing.flow');
      if (method === 'covered_countries') return ['VN'];
      if (method === 'save_scope') return true;
      if (method === 'start') return { country_code: 'VN', filings: [{ key }] };
      if (method === 'generate') {
        submitted = args[3];
        return { pending: false };
      }
      assert.equal(method, 'scope');
      return { wizard_id: 23, country: 'VN', filing_key: args[1], period_kind: 'range', values: defaults,
        fields: Object.keys(defaults).map(name => ({ name, type: 'date' })) };
    },
  };
  function component(file, name, marker) {
    const src = read('../../pb_govt_reports/static/src/js/' + file + '.js');
    const body = src.slice(src.indexOf(marker), src.lastIndexOf('registry.category('));
    return require('node:vm').runInNewContext(body.replace('export class', 'class') + '\n' + name, {
      Component: class {}, HubBackChip: {}, _t: s => s, useState: s => s, useService: () => orm,
      ic: () => {}, useNavigationState: (_, key, fn) => { snapshot = fn; return memory; },
      openHub: (_, action) => { opened = action; }, hubBack: () => null, onWillStart: fn => { start = fn; },
      user: { activeCompany: { id: 1 } },
    });
  }
  const Board = component('govt_reports', 'PbGovtReports', 'let returnTo');
  const Flow = component('filing_flow', 'PbFilingFlow', 'const MODEL =');
  const board = new Board();
  board.props = {};
  board.setup();
  await start();
  assert.equal(board.state.month, '2027-01');
  board.onMonth({ target: { value: '2028-02' } });
  board.generate(key);
  assert.equal(opened.tag, 'pb_filing_flow');
  const flow = new Flow();
  flow.props = { action: opened };
  flow.setup();
  await start();
  const leap = { date_from: '2028-02-01', date_to: '2028-02-29' };
  assert.deepEqual({ ...flow.state.form }, leap);
  await flow.generate();
  assert.deepEqual({ ...submitted }, leap);
  flow.state.form.date_to = '2028-02-23';
  await flow.backToFilings();
  await flow.pickFiling(key);
  assert.equal(flow.payload.date_to, '2028-02-23');
  await flow.backToFilings();
  await flow.pickFiling('another');
  assert.deepEqual({ ...flow.payload }, leap);
  // The hub stores the board state when leaving and restores it on Back.
  async function back() {
    memory = snapshot();
    const restored = new Board();
    restored.props = {};
    restored.setup();
    await start();
    return restored;
  }
  const board2 = await back();
  assert.equal(board2.state.month, '2028-02');
  board2.onMonth({ target: { value: '2026-03' } });
  board2.generate(key);
  const board3 = await back();
  board3.generate('another');
  assert.deepEqual({ ...opened.context.pb_filing_period }, { from: '2026-03-01', to: '2026-03-31' });
  const tax = await back();
  tax.onMonth({ target: { value: '2026-02' } });
  tax.openForm({ id: 42 });
  assert.deepEqual({ ...opened.context }, { pb_form_id: 42, pb_filing_month: '2026-02' });
  const direct = new Flow();
  direct.props = {};
  direct.setup();
  await start();
  await direct.pickFiling(key);
  assert.deepEqual({ ...direct.payload }, defaults);
});

test('Audit chips and day headings use the reader’s calendar across midnight and daylight saving', async () => {
  const src = read('../../pb_audit/static/src/js/pb_audit.js');
  const body = src.slice(src.indexOf('const MODEL'), src.indexOf('registry.category('));
  let clock;
  class Clock extends Date {
    constructor(...args) { super(...(args.length ? args : [clock])); }
  }
  const Audit = require('node:vm').runInNewContext(body.replace('export class', 'class') + '\nPbAudit', {
    Component: class {}, Date: Clock, _t: (s, n) => s.replace('%s', n),
  });
  for (const [timezone, instant, today, yesterday, first] of [
    ['Asia/Ho_Chi_Minh', '2029-12-31T17:00:01Z', '2030-01-01', '2029-12-31', '2029-12-26'],
    ['Australia/Sydney', '2026-10-04T13:00:01Z', '2026-10-05', '2026-10-04', '2026-09-29'],
    ['America/Los_Angeles', '2026-11-02T07:59:59Z', '2026-11-01', '2026-10-31', '2026-10-26'],
  ]) {
    clock = instant;
    const screen = new Audit();
    screen.state = { kpis: { timezone }, filters: {} };
    screen.reloadCurrent = async () => {};
    await screen.quickToday();
    assert.deepEqual(screen.state.filters, { date_from: today, date_to: today });
    assert.equal(screen._dayLabel(today), 'Today');
    assert.equal(screen._dayLabel(yesterday), 'Yesterday');
    await screen.quickWeek();
    assert.deepEqual(screen.state.filters, { date_from: first, date_to: today });
    assert.equal(screen.eventCount(1), '1 event');
    assert.equal(screen.eventCount(2), '2 events');
  }
});

test('tax tiles pass the month, use the returned calendar and never substitute a period after a refusal', async () => {
  const src = read('../../pb_form_lines/static/src/js/gov_filing_flow.js');
  const body = src.slice(src.indexOf('const MODEL'), src.indexOf('registry.category('));
  let start, reply;
  const orm = { async call(model, method, args) {
    assert.deepEqual([model, method, ...args], ['pb.gov.form.board', 'flow_start', 42, '2026-02']);
    if (!reply) throw { data: { message: 'No period for February' } };
    return { id: 42, period_kind: reply[0], default_period: reply[1], schemes: [] };
  } };
  const Form = require('node:vm').runInNewContext(body.replace('export class', 'class') + '\nPbGovFiling', {
    Component: class {}, HubBackChip: {}, useState: x => x, hubBack: () => null, pbfIcon: () => {},
    _t: s => s, useService: () => orm, onWillStart: fn => { start = fn; },
  });
  for (reply of [['month', '2026-02'], ['quarter', '2025-Q4'], ['tax_year', '2025'], null]) {
    const form = new Form();
    form.props = { action: { context: { pb_form_id: 42, pb_filing_month: '2026-02' } } };
    form.setup();
    await start();
    assert.equal(form.periodKey, reply ? reply[1] : '');
    assert.equal(form.state.error, reply ? '' : 'No period for February');
    assert.equal(Boolean(form.form), !!reply);
  }
  assert.match(read('../../pb_form_lines/static/src/xml/gov_filing_flow.xml'), /role="alert" t-esc="state.error"/);
});

test('the filings board sends and keeps only a month the person chose, and keeps it once', async () => {
  const src = read('../../pb_govt_reports/static/src/js/govt_reports.js');
  const body = src.slice(src.indexOf('let returnTo'), src.indexOf('registry.category('));
  const opened = [], user = { activeCompany: { id: 1 } };
  let start, memory = null;
  const Board = require('node:vm').runInNewContext(body.replace('export class', 'class') + '\nPbGovtReports', {
    Component: class {}, HubBackChip: {}, useState: x => x, hubBack: () => null, ic: () => {}, user, console,
    _t: s => s, onWillStart: fn => { start = fn; }, useNavigationState: () => memory,
    openHub: (action, target) => opened.push(target),
    useService: () => ({ async call(model, method, [country]) {
      return method === 'covered_countries' ? ['VN']
        : { country_code: country || 'VN', wizard_model: 'w', period: { month: '2027-01' } };
    } }),
  });
  const board = async () => { const b = new Board(); b.props = {}; b.setup(); await start(); return b; };
  const open = b => { b._opening = false; b.openForm({ id: 7 }); return opened.at(-1).context.pb_filing_month; };
  let b = await board();
  assert.equal(open(b), null);                      // each form picks its usual period
  b = await board();
  assert.deepEqual([b.state.month, b.state.chosen], ['2027-01', false]);
  b.onMonth({ target: { value: '2026-03' } });
  b.onMonth({ target: { value: '' } });
  assert.equal(open(b), '2026-03');
  b = await board();                                // browser Back, or X: a new board
  assert.equal(b.state.month, '2026-03');
  b.generate('bhxhdstk01');
  assert.deepEqual({ ...opened.at(-1).context.pb_filing_period }, { from: '2026-03-01', to: '2026-03-31' });
  b = await board();
  assert.equal(open(b), '2026-03');
  user.activeCompany = { id: 2 };                   // another company never inherits it
  assert.equal((await board()).state.month, '2027-01');
  user.activeCompany = { id: 1 };
  assert.equal((await board()).state.month, '2027-01');
  memory = { month: '2026-05', country: 'VN' };     // the back chip
  b = await board();
  assert.equal(open(b), '2026-05');
});

test('the wall preview has readable colours, a named audience and a draft-only prompt', () => {
  const css = read('../../pb_me_portal_comm/static/src/backend/studio.scss');
  const xml = read('../../pb_me_portal_comm/static/src/backend/studio.xml');
  assert.match(css, /\.pbgs-side \.wh-summary \{ padding: 16px/);
  const preview = css.slice(css.indexOf('.pbgs-side .wh-studio-preview'));
  assert.match(preview, /background: #241f52;\s*&, h3, p, label, small \{ color: #fff/);
  assert.match(preview, /select, select option \{\s*color: #241f52;\s*background-color: #fff;/);
  const [r, g, b] = [0x24, 0x1f, 0x52].map(v => ((v / 255 + 0.055) / 1.055) ** 2.4);
  assert.ok(1.05 / (0.05 + 0.2126 * r + 0.7152 * g + 0.0722 * b) >= 4.5);
  assert.match(xml, /class="pbgs-card wh-summary"/);
  assert.match(xml, /<option value="">Everyone in this company<\/option>/);
  assert.match(xml, /<strong t-if="!locked"[^>]+readyToPublish/);
});

test('the translated screen labels have working source references in both languages', () => {
  const phrases = {
    pb_audit: ['Top actors', '1 event', '%s events', '%s available'],
    pb_payrun_results: ['Open results', 'Employee', 'Employees', 'Results exported to Excel'],
    pb_me_portal_comm: ['Preview audience', 'Everyone in this company', 'Item so far', 'Published', 'Published to the employee wall.'],
    pb_business_trip: ['Trip dates', 'Trip dates and costs'],
    pb_payroll_ai_insights: ["Hello! I'm PayAI", 'Ask a payroll question or request a report or chart.'],
    pb_ask_hr: ['Find a number, a name or a word'],
    pb_govt_reports: ['We hid %s fields that only apply to other forms.',
      'Reference %s. The file will be ready once the request is approved.', 'Payment frequency', 'What changed',
      'Registered hospital code', 'Monthly', 'Every three months', 'Every six months', 'Yearly', 'Once'],
    pb_form_lines: ['Choose a valid month.', 'This form has no filing period for %s. Choose another month.'],
  };
  for (const [module, words] of Object.entries(phrases)) {
    for (const file of [module + '.pot', 'vi_VN.po', 'id_ID.po']) {
      const blocks = read('../../' + module + '/i18n/' + file).split(/\n\s*\n/);
      for (const word of words) {
        const found = blocks.filter(b => b.includes('\nmsgid ' + JSON.stringify(word) + '\n'));
        assert.equal(found.length, 1, module + ' ' + file + ' ' + word);
        const [entry] = found;
        const ref = entry.match(/^#: code:addons\/(\S+):\d+/m)?.[1];
        assert.ok(ref?.startsWith(module + '/') && read('../../' + ref).includes(word), entry);
        assert.ok(entry.includes('#. odoo-' + (ref.endsWith('.py') ? 'python' : 'javascript')), entry);
        if (file.endsWith('.pot')) continue;
        const value = entry.split('\nmsgstr ')[1].trim().split('\n').map(s => JSON.parse(s)).join('');
        assert.ok(value && value !== word, entry);
        assert.equal(value.split('%s').length, word.split('%s').length);
        assert.doesNotMatch(value, /Diễn viên|Kết quả mở|tuyến đường nói có|I can generate/i);
        if (word === 'Published to the employee wall.' && file === 'vi_VN.po') assert.match(value, /^Đã đăng/);
        if (word === 'Open results' && file === 'vi_VN.po') assert.equal(value, 'Mở kết quả');
      }
    }
  }
  assert.match(read('../../pb_ask_hr/static/src/xml/askhr_lens.xml'), /searchPlaceholder.translate="Find a number/);
  assert.match(read('../../pb_payrun_results/static/src/xml/payrun_results.xml'), />Employee<\/t><t t-else="">Employees<\/t>/);
});
