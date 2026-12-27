// Offline checks only. No browser, credentials, media, speech or practice database.
const assert = require('node:assert/strict');
const { EventEmitter } = require('node:events');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const vm = require('node:vm');
const cfg = require('../config');
const { Kit } = require('../kit');
const { Office, officeStorage, installOfficeHelpers, officePointer, words } = require('../office');
const { caseKeys, loadCase } = require('../scenarios');
const { isoDate } = require('../cases/common');
const { writeCatalog } = require('../catalog');
const { vtt } = require('../captions');

const keys = caseKeys().filter(key => key.startsWith('office.'));
assert.equal(keys.length, 4);
const { meta } = loadCase(keys[0]);
const kit = new Kit(meta);
assert.deepEqual(kit.profile.viewport, { width: 1280, height: 720 });
assert.equal(kit.profile.deviceScaleFactor, 1.5);
assert.ok(!kit.profile.hasTouch && !kit.profile.isMobile);
assert.equal(new Kit({ key: 'phone' }).profile, cfg.profiles.phone);

async function timing() {
  const now = Date.now;
  try {
    let ms = kit.started = 1000;
    Date.now = () => ms;
    kit.hold = async duration => { ms += duration; };
    kit.narration = { measure: async () => 0 };
    const guarded = [];
    kit.office = { checkOverlays: async where => guarded.push(where) };
    kit.brandCheck = kit._screenLanguage = async () => {};
    const title = words('Look here.', 'Xem ở đây.', 'Lihat di sini.');
    const chapter = words('Check the week', 'Kiểm tra tuần', 'Periksa minggu');
    await kit.step(title, { chapter });
    await kit.step(title);
    await kit.step(title, { chapter });
    await kit.endStep();
    assert.equal(ms - kit.started, 16500);
    assert.deepEqual(guarded, ['step 1', 'step 2', 'step 3']);
    assert.deepEqual(kit.chapters.map(c => c.start), [0, 11]);
    assert.deepEqual(kit.chapters[0].title, chapter);
    assert.equal(vtt(kit.cues, 16.5, 'id').match(/Lihat di sini/g).length, 3);
    // Preparing the next line need not wait for the previous caption to
    // finish. Moving to that line still must, even for a long spoken cue.
    let finishReading, measured = false;
    kit.until = ms + 1700;
    kit.hold = duration => new Promise(resolve => {
      finishReading = () => { ms += duration; resolve(); };
    });
    kit.narration = { measure: async () => { measured = true; return 6200; } };
    const next = kit.step(title);
    assert.equal(measured, true);
    assert.equal(kit.cues.length, 3);
    finishReading();
    await next;
    assert.equal(kit.cues.at(-1).start, 18.2);
    assert.equal(kit.until - ms, 6600);
  } finally {
    Date.now = now;
  }
}

async function preferences() {
  const origin = new URL(cfg.base).origin;
  const initial = officeStorage(origin);
  assert.deepEqual(initial.cookies, []);
  assert.deepEqual(initial.origins.map(item => item.origin), [origin]);
  const storage = new Map(initial.origins[0].localStorage.map(({ name, value }) => [name, value]));
  const history = JSON.stringify(['hub_home', 'dashboard', 'hub_pay', 'payruns', 'newhire',
    'hub_workforce', 'wftoday', 'wftimeoff', 'wfclose']);
  assert.deepEqual(Object.fromEntries(storage), { pbLearnWelcomeAnswered: 'later', pbLearnSeenScreens: history });
  for (const [key, lens] of [['approve-leave', 'timeoff'], ['close-the-time', 'close']]) {
    const { meta } = loadCase('office.' + key);
    assert.equal(meta.workforceLens, lens);
    const saved = officeStorage(origin, meta.workforceLens).origins[0].localStorage;
    assert.equal(saved.find(item => item.name === 'pbms.lens.v1').value, lens);
  }
  const page = new EventEmitter();
  const office = new Office(page, meta, cfg.langs.vi);
  const info = { db: 'hv_demo', uid: 7, username: meta.login, user_context: { lang: 'en_US' },
    pb_tenancy: { release: 'practice-release' },
    user_companies: { allowed_companies: { 2: { id: 2, name: 'DEMO Sunrise Trading' } } } };
  const writes = [];
  office.rpc = async (url, params) => {
    if (url === '/web/session/get_session_info') return info;
    assert.equal(url, '/web/dataset/call_kw/res.users/write');
    assert.deepEqual(params.args[0], [7]);
    assert.deepEqual(params.kwargs.context.allowed_company_ids, [2]);
    assert.equal(params.kwargs.context.lang, info.user_context.lang);
    info.user_context.lang = params.args[1].lang;
    writes.push(info.user_context.lang);
    return true;
  };
  info.db = 'other';
  await assert.rejects(office.open('vi'), /practice officer/);
  info.db = 'hv_demo';
  info.user_companies.allowed_companies[3] = { name: 'Other' };
  await assert.rejects(office.open('vi'), /practice officer/);
  delete info.user_companies.allowed_companies[3];
  assert.deepEqual(writes, []);
  const scripts = [];
  page.context = () => ({ addInitScript: async (script, args) => scripts.push({ script, args }) });
  const navigate = (origin, target) => {
    const window = {};
    window.top = window;
    for (const { script, args } of scripts) {
      const context = { window, location: { origin }, args,
        localStorage: { setItem: (key, value) => target.set(key, value) } };
      vm.runInNewContext(`(${script})(args)`, context);
    }
  };
  page.goto = async () => {
    navigate(origin, storage);
    assert.equal(storage.get('pb_learn.fieldHelpHint.7'), '1');
    throw new Error('simulated navigation failure');
  };
  await assert.rejects(office.open('vi'), /navigation failure/);
  const other = new Map();
  navigate('https://unrelated.example', other);
  assert.equal(other.size, 0);
  navigate(origin, storage);
  assert.deepEqual(Object.fromEntries(storage), {
    pbLearnWelcomeAnswered: 'later', pbLearnSeenScreens: history, 'pb_learn.fieldHelpHint.7': '1',
    'pb_tenancy.seen_release': 'practice-release',
  });
  await office.restore();
  await office.restore();
  assert.deepEqual(writes, ['vi_VN', 'en_US']);
}

async function overlays() {
  const origin = new URL(cfg.base).origin;
  const scripts = [];
  await installOfficeHelpers({ addInitScript: async (script, args) => scripts.push({ script, args }) }, origin);
  for (const className of ['lrn-welcome', 'lrn-fh-hint', 'lrn-hmoment first', 'lrn-fieldcard in',
    'lrn-hmoment milestone', 'lrn-coach', 'lrn-scoverlay', 'o_tour_pointer', 'o_notification d-flex']) {
    const page = new EventEmitter();
    const office = new Office(page, meta, cfg.langs.en);
    let inspect, visible = false;
    const element = name => ({
      className: name, checkVisibility: () => name !== className || visible,
      getBoundingClientRect: () => ({ width: 80, height: 40, left: 10, top: 10, right: 90, bottom: 50 }),
    });
    // The plain success notification has no action button and stays allowed.
    let elements = ['lrn-fab', 'lrn-i', 'o_notification', className].map(element);
    // Simulate a fresh window and document on every navigation. Only this
    // tab's session storage and the registered context scripts survive.
    const storage = new Map();
    function navigate(url = origin, frame = false) {
      const window = {};
      window.top = frame ? {} : window;
      const events = {};
      const document = { body: null, createElement: () => ({ style: {} }), addEventListener() {},
        querySelectorAll: selectors => elements.filter(el => selectors.split(',').some(sel =>
          sel === '.' + el.className.split(' ')[0] ||
          (sel === '.o_notification:has(.o_notification_buttons)' && el.className === 'o_notification d-flex'))) };
      const context = vm.createContext({
        window, document, location: { origin: url }, innerWidth: 1280, innerHeight: 720,
        sessionStorage: { getItem: key => storage.get(key) ?? null, setItem: (key, value) => storage.set(key, value) },
        addEventListener: (key, fn) => { events[key] = fn; },
        MutationObserver: class { constructor(fn) { inspect = fn; } observe(target) { assert.equal(target, document); } },
      });
      for (const { script, args } of scripts) {
        context.args = args;
        vm.runInContext(`(${script})(args)`, context);
      }
      page.evaluate = fn => vm.runInContext(`(${fn})()`, context);
      if (frame || url !== origin) {
        assert.equal(window.hvCheckOverlay, undefined);
        assert.deepEqual(events, {});
        return;
      }
      assert.equal(typeof window.hvCheckOverlay, 'function');
      assert.equal(typeof events.mousedown, 'function');
      assert.equal(typeof events['hv-selection'], 'function');
      let dot;
      events.mousemove({ clientX: 8, clientY: 12 });
      document.body = { innerText: '', appendChild: el => { dot = el; } };
      events.mousemove({ clientX: 10, clientY: 20 });
      assert.equal(dot.style.left, '10px');
      inspect();
      return { window, document, events, dot };
    }
    navigate('https://unrelated.example');
    navigate(origin, true);
    visible = true;
    const login = navigate();
    login.document.body.innerText = cfg.brandWord.source;
    inspect();
    assert.equal(storage.size, 0);
    visible = false;
    navigate();
    await office.checkOverlays('first screen');
    const reloaded = navigate();
    await office.checkOverlays('step 11');
    assert.equal(reloaded.window.hvBrandHit, false);
    // A transient hit on a new document must count even before the first
    // step checks it, and even if the board reloads again immediately.
    const next = navigate();
    visible = true;
    next.document.body.innerText = cfg.brandWord.source;
    const motion = { type: 'attributes', attributeName: 'style', target: next.dot };
    inspect([motion]);
    assert.equal(next.window.hvBrandHit, false);
    inspect([motion, { type: 'attributes', attributeName: 'style', target: element(className) }]);
    elements = [];
    next.document.body.innerText = '';
    inspect();
    await assert.rejects(office.checkOverlays('step 11'), new RegExp('step 11: ' + className));
    const last = navigate();
    assert.equal(last.window.hvBrandHit, true);
    await assert.rejects(office.checkOverlays('end'), new RegExp('end: ' + className));
    reloaded.events.pageshow({ persisted: true });
    assert.equal(reloaded.window.hvBrandHit, true);
    assert.equal(reloaded.window.hvCheckOverlay(), className);
  }
}

function pointerTarget(box, icons = [], lines = []) {
  const rect = ({ x, y, width, height }) => ({ left: x, top: y, width, height, right: x + width, bottom: y + height });
  const el = { getBoundingClientRect: () => rect(box), clientLeft: 1, clientTop: 1, contains: hit => hit === el };
  const document = {
    querySelectorAll: selector => selector.includes('lrn-i') ? icons.map(r => ({ getClientRects: () => [rect(r)] })) : [{}],
    createRange: () => ({ selectNodeContents() {}, getClientRects: () => lines.map(rect) }),
    createTreeWalker: () => {
      const nodes = [{ data: 'label', parentElement: { closest: () => null } }];
      return { nextNode: () => nodes.pop() };
    },
    elementFromPoint: (x, y) => x >= box.x && x < box.x + box.width && y >= box.y && y < box.y + box.height ? el : null,
  };
  const plan = vm.runInNewContext(`(${officePointer})`, {
    document, innerWidth: 1280, innerHeight: 720, NodeFilter: { SHOW_TEXT: 4 },
  });
  return { evaluate: async (fn, start) => {
    assert.equal(fn, officePointer);
    return plan(el, start);
  } };
}

async function pointerSafety() {
  const desktop = new Kit(meta);
  const path = [];
  desktop.page = { mouse: { move: async (x, y, { steps }) => {
    const [a, b] = path.at(-1) || [x, y];
    for (let i = 1; i <= steps; i++) path.push([a + (x - a) * i / steps, b + (y - b) * i / steps]);
  } } };
  const target = (x, y) => pointerTarget({ x: x - 10, y: y - 10, width: 20, height: 20 });
  await desktop.moveOfficePointer(target(180, 22));
  await desktop.moveOfficePointer(target(1040, 200));
  assert.equal(await desktop.moveOfficePointer(target(1200, 100)), undefined);
  await desktop.moveOfficePointer(target(720, 80));
  assert.ok(path.every(([x, y]) => x <= 840 || y >= 180));

  const row = { x: 742, y: 294, width: 230, height: 38 };
  const dotted = [{ x: 425, y: 300, width: 170, height: 18 }, { x: 425, y: 318, width: 60, height: 18 }];
  const icon = { x: 795, y: 301, width: 24, height: 24 };
  const targetRow = pointerTarget(row, [icon], dotted);
  for (const x of [795, 845, 857, 895]) {
    icon.x = x;
    path.length = 0;
    path.push([180, 313]);
    desktop.lastPoint = { x: 180, y: 313 };
    const position = await desktop.moveOfficePointer(targetRow);
    assert.ok(position);
    assert.deepEqual(path.at(-1), [row.x + 1 + position.x, row.y + 1 + position.y]);
    for (const r of [icon, ...dotted]) {
      assert.ok(path.every(([px, py]) => px < r.x || px >= r.x + r.width || py < r.y || py >= r.y + r.height));
    }
    assert.ok(path.some(([, py]) => py !== 313), 'detour around the dotted text');
    assert.ok(path.length - 1 <= 10, 'one movement budget across the detour');
  }
  // A fully dotted target is outlined from just outside its text.
  assert.equal(await desktop.moveOfficePointer(pointerTarget(dotted[0], [], dotted)), undefined);
  const [x, y] = path.at(-1);
  assert.ok(x < 425 || x >= 595 || y < 300 || y >= 318);

  // A centre click would open help. The real click must reuse the safe offset.
  icon.x = 845;
  desktop.office = { settle: async () => row, checkOverlays: async () => {} };
  desktop.highlight = desktop.hold = async () => {};
  let clicked;
  await desktop.tap({ ...targetRow, isEnabled: async () => true, click: async options => { clicked = options.position; } });
  assert.ok(clicked && (Math.abs(clicked.x - 114) > 12 || Math.abs(clicked.y - 18) > 12));
}

async function leaveLayout() {
  const { meta: leave, measureCard } = loadCase('office.approve-leave');
  const box = (title, left, width) => ({
    title, scrollWidth: width, clientWidth: width, height: 16,
    contains(hit) { return this === hit; },
    getBoundingClientRect() { return { left, right: left + width, width, top: 10, bottom: 10 + this.height, height: this.height }; },
  });
  const status = box('Waiting', 200, 100);
  const dates = box('Dates', 40, 140);
  const approve = box('Approve', 310, 32);
  const refuse = box('Refuse', 350, 32);
  const card = { width: 420, getBoundingClientRect() { return this; }, querySelector: () => status,
    querySelectorAll: selector => selector === '.acts > button' ? [approve, refuse] : [status, dates] };
  const measure = vm.runInNewContext(`(${measureCard})`, {
    getComputedStyle: () => ({ lineHeight: '16px' }),
    document: { elementFromPoint: x => [status, dates, approve, refuse].find(el => {
      const r = el.getBoundingClientRect();
      return x >= r.left && x < r.right;
    }) },
  });
  assert.equal(measure(card).problems.length, 0);
  card.width = 419.9;
  assert.match(measure(card).problems.join(), /420 px/);
  card.width = 500;
  dates.height = 48;
  assert.match(measure(card).problems.join(), /Dates/);
  dates.height = 16;
  dates.scrollWidth += 12;
  assert.match(measure(card).problems.join(), /clipped/);
  dates.scrollWidth = dates.clientWidth;
  status.getBoundingClientRect = () => ({ left: 280, right: 370, width: 90, top: 10, bottom: 26, height: 16 });
  assert.match(measure(card).problems.join(), /overlaps Approve.*overlaps Refuse/);

  for (const narrow of [false, true]) {
    let open = true, folded = false;
    const toggle = { getAttribute: async () => String(open), press: async key => { assert.equal(key, 'Enter'); open = false; } };
    const row = { filter() { return this; }, evaluate: async fn => {
      if (fn !== measureCard) return;
      assert.equal(open, false);
      return narrow && !folded ? { width: 390, problems: ['too narrow'] } : { width: 620, problems: [] };
    } };
    const fold = { isVisible: async () => !folded, press: async key => { assert.equal(key, 'Enter'); folded = true; } };
    const page = { getByText: () => ({}), locator: selector => {
      if (selector.includes('wf-leave-queue')) return page;
      if (selector === '.q-card') return row;
      if (selector.includes('wf-leave-filters')) return toggle;
      if (selector.includes('pbms-dock__x')) return fold;
      return { waitFor: async () => assert.ok(selector.includes('is-collapsed') ? folded : !open) };
    } };
    await leave.prepare({ page, settle: async el => assert.equal(el, row) });
    assert.equal(folded, narrow);
  }
}

async function payrollPointer() {
  const pay = loadCase('office.run-a-pay-run');
  const desktop = new Kit(pay.meta);
  const moves = [], outlines = [];
  const target = selector => ({
    selector, locator: child => target(selector + ' ' + child), filter() { return this; },
    getAttribute: async () => '42', waitFor: async () => {},
    evaluate: async (fn, args) => {
      if (fn === officePointer) return pointerTarget(await desktop.office.settle({ selector })).evaluate(fn, args);
      if (args?.duration) outlines.push(selector);
    },
  });
  desktop.page = { locator: target, getByText: target, getByRole: target,
    mouse: { move: async (x, y) => moves.push([x, y]) } };
  desktop.office = { settle: async el => ({
    x: el.selector.endsWith('.pbr-lh-row .pbr-lh-n') ? 480 : 520, y: 420, width: 28, height: 20,
  }) };
  let cue = 0;
  desktop.step = async () => { if (++cue === 2) throw new Error('end of first cue'); };
  await assert.rejects(pay.run(desktop, {}), /end of first cue/);
  assert.deepEqual(moves, [[494, 430]]);
  assert.equal(outlines.length, 1);
  assert.match(outlines[0], /\.pbr-lh-row \.pbr-lh-t$/);
}

async function payrollLanguages() {
  const pay = loadCase('office.run-a-pay-run');
  const month = isoDate().slice(0, 7);
  const name = 'Sunrise · ' + month;
  for (const [lang, gross, deductions, net, submit] of [
    ['en', 'Gross', 'Deductions', 'Net pay', 'Submit for approval'],
    ['vi', 'Tổng thu nhập', 'Khấu trừ', 'Thực nhận', 'Gửi để phê duyệt'],
    ['id', 'Gross', 'Potongan', 'Net pay', 'Submit for approval'],
    ['id', 'Gross', 'Deductions', 'Net pay', 'Submit for approval'],
  ]) {
    const office = new Office(new EventEmitter(), pay.meta, cfg.langs[lang]);
    office.lang = lang;
    const labels = [gross, deductions, net, submit];
    const taps = [], cues = [], amounts = ['₫57.1M', '₫6.9M'];
    const target = selector => ({
      selector, waitFor: async () => {}, getAttribute: async () => '42', count: async () => 0,
      locator: child => target(selector + ' ' + child), nth: i => target(selector + '#' + i),
      filter(options) { assert.ok(!options.hasText); return this; },
      textContent: async () => '  ' + labels.shift() + '  ',
    });
    office.call = async () => ({ lanes: { approval_pending: { rows: [{
      id: 42, name, month, state: 'approval_pending', employees: 3, net: 50155500,
      balance_ok: true, approval: { with: 'Bao Do', blocked: false },
    }] } } });
    const page = { locator: target, getByText: target, getByRole: target };
    const kit = { page, office, step: async title => cues.push(title), highlight: async () => {},
      tap: async el => taps.push(el.selector), check: async (_, check) => assert.equal(await check(), true),
      text: async ({ selector }) => {
        if (selector.endsWith('.v')) return amounts.shift();
        if (selector.endsWith('.full')) return '₫50.155.500 VND';
        if (selector.endsWith('.who')) return 'Bao Do';
        return '3';
      },
    };
    await pay.run(kit);
    for (const [step, label] of [[6, gross], [7, deductions], [8, net], [10, submit]]) {
      assert.ok(cues[step - 1][lang].includes(label));
    }
    if (lang === 'en') assert.match(cues[6].id, /^Potongan /);
    assert.equal(taps.length, 2);
    assert.match(taps[1], /\.pf > button\.pbr-btn\.primary$/);
    assert.equal(cues.length, 11);
    assert.equal(labels.length + amounts.length, 0);
  }
}

async function hireConfirmation() {
  const { verifyHire } = loadCase('office.add-an-employee');
  const notice = 'No welcome link: Linh has no sign-in yet. Once one is made in Access, these are waiting for them on My Payobook.';
  const legs = [{ key: 'asks', ok: true }, { key: 'invite', ok: false, message: notice }];
  const result = { employee_id: 11, contract_id: 42, result: { legs } };
  const employees = [{ id: 11, name: 'Linh Vu', department_id: [3, 'Sales'], payroll_country: 'VN', user_id: false }];
  const contracts = [{ id: 42, employee_id: [11, 'Linh Vu'], state: 'open', date_start: isoDate(), wage: 18000000 }];
  const office = { call: async (model, method, args, options) => {
    assert.equal(method, 'search_read');
    assert.equal(options.limit, 2);
    if (model === 'hr.employee') {
      assert.deepEqual(args, [[['name', '=', 'Linh Vu']]]);
      return employees;
    }
    assert.equal(model, 'hr.contract');
    assert.deepEqual(args, [[['employee_id', '=', 11]]]);
    return contracts;
  } };
  const check = (alerts = [notice]) => verifyHire(office, result, 'Linh Vu', 'Sales', alerts, en => en);
  assert.equal(await check(), true);
  await assert.rejects(check([]), assert.AssertionError);
  await assert.rejects(check([notice, 'Extra warning']), assert.AssertionError);
  legs.push({ key: 'letter', ok: false, message: 'PDF failed' });
  await assert.rejects(check(), /Letter and sign-in/);
  legs.pop();
  legs[1].message = 'Unexpected invitation failure';
  await assert.rejects(check([legs[1].message]), assert.AssertionError);
  legs[1].message = notice;
  employees.push({ ...employees[0], id: 12 });
  await assert.rejects(check(), /only the employee/);
  employees.pop();
  contracts.push({ ...contracts[0], id: 43 });
  await assert.rejects(check(), /only the contract/);
}

async function settling() {
  const page = new EventEmitter();
  const office = new Office(page, meta, cfg.langs.en);
  const request = { resourceType: () => 'xhr' };
  const now = Date.now;
  let ms = 0;
  try {
    Date.now = () => ms;
    page.emit('request', request);
    page.locator = () => ({ count: async () => Number(ms < 450) });
    page.waitForTimeout = async duration => {
      ms += duration;
      if (ms >= 325) page.emit('requestfinished', request);
    };
    const target = { waitFor: async () => {}, boundingBox: async () => ({ x: ms < 650 ? 5 : 10 }) };
    assert.deepEqual(await office.settle(target), { x: 10 });
    assert.ok(ms >= 900);
    let before = ms;
    await office.settle(target);
    await office.settle(target);
    assert.equal(ms, before, 'unchanged hover and click need no further quiet periods');
    target.boundingBox = async () => ({ x: 30 });
    await office.settle(target);
    assert.ok(ms >= before + 250, 'the target moved');
    before = ms;
    page.emit('request', request);
    page.emit('requestfinished', request);
    await office.settle(target);
    assert.ok(ms >= before + 250, 'a request intervened');
    before = ms;
    page.locator = () => ({ count: async () => Number(ms < before + 100) });
    await office.settle(target);
    assert.ok(ms >= before + 350, 'the loading indicator was visible');
    page.emit('request', request);
    page.waitForTimeout = async duration => { ms += duration; };
    await assert.rejects(office.settle(target), /1 requests pending/);
  } finally {
    Date.now = now;
  }
}

function catalog() {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'hv-office-'));
  try {
    const dir = path.join(root, meta.key, 'en');
    fs.mkdirSync(dir, { recursive: true });
    const previous = ['.mp4', '.silent.mp4', '.en.vtt', '.vi.vtt', '.id.vtt'];
    for (const ext of previous) fs.writeFileSync(path.join(dir, meta.key + '.en' + ext), 'stale');
    new Kit(meta, { outDir: dir }).failOffice({
      key: meta.key, lang: 'en', shape: 'wide', role: 'office', passed: false, chapters: kit.chapters,
    });
    assert.deepEqual(fs.readdirSync(dir), ['run.json']);
    writeCatalog(root);
    const entries = JSON.parse(fs.readFileSync(path.join(root, 'catalog.json')));
    for (const entry of entries) {
      if (!keys.includes(entry.key)) {
        assert.equal(entry.shape, 'phone');
        continue;
      }
      assert.equal(entry.group, 'Back office');
      assert.equal(entry.role, 'office');
      assert.equal(entry.shape, 'wide');
      assert.ok(entry.pages[0].startsWith('/bizapp/'));
      assert.ok(!cfg.brandWord.test(JSON.stringify(entry)));
      if (entry.key === meta.key) {
        const failed = entry.langs.en;
        assert.deepEqual(failed.chapters, kit.chapters);
        assert.equal(failed.file, null);
        assert.equal(failed.silent, null);
        assert.deepEqual(failed.subs, {});
      }
    }
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
}

async function test() {
  await timing();
  await preferences();
  await overlays();
  await pointerSafety();
  await leaveLayout();
  await payrollPointer();
  await payrollLanguages();
  await hireConfirmation();
  await settling();
  catalog();
  console.log('PASS desktop timing, practice scope, preferences, overlays, pointer, leave layout, hire checks, language recovery, settling and catalog');
}
test().catch(error => { console.error(error); process.exitCode = 1; });
