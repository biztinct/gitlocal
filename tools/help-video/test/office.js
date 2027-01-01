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
const { revealTarget, cueDuration } = require('../office-cue');
const { caseKeys, loadCase, screenLanguages } = require('../scenarios');
const { isoDate, nextWeekday, printedDay } = require('../cases/common');
const { writeCatalog } = require('../catalog');
const { minimumMs, screenWords, vtt } = require('../captions');

const keys = caseKeys().filter(key => key.startsWith('office.'));
assert.equal(keys.length, 81);
const { meta } = loadCase('office.add-an-employee');
const kit = new Kit(meta);
assert.deepEqual(kit.profile.viewport, { width: 1280, height: 720 });
assert.equal(kit.profile.deviceScaleFactor, 1.5);
assert.ok(!kit.profile.hasTouch && !kit.profile.isMobile);
assert.equal(new Kit({ key: 'phone' }).profile, cfg.profiles.phone);

function scrolling() {
  const moves = [];
  const document = { scrollingElement: { scrollBy() { assert.fail('Moved the document'); } } };
  const studio = {
    getBoundingClientRect: () => ({ top: 46, bottom: 720 }),
    querySelector: () => ({ getBoundingClientRect: () => ({ bottom: 98 }) }),
    scrollBy: ({ top, behavior }) => { assert.equal(behavior, 'instant'); moves.push(top); },
  };
  const reveal = vm.runInNewContext(`(${revealTarget})`, {
    document, innerHeight: 720, getComputedStyle: () => ({ overflowY: 'auto' }),
  });
  const field = (top, sticky = false) => ({
    closest: selector => selector === '.pbim.pbgs' ? studio : sticky,
    getBoundingClientRect: () => ({ top, bottom: top + 30 }),
  });
  reveal(field(900));
  reveal(field(55));
  reveal(field(380));
  reveal(field(710, true));
  assert.deepEqual(moves, [506, -339], 'only the inner form scrolls, keeping the header and rail in place');
  reveal(field(670), true);
  assert.equal(moves.length, 2, 'a visible second outline leaves the primary target in place');
  reveal(field(740), true);
  assert.deepEqual(moves, [506, -339, 55], 'scroll just enough for the second outline');
  const railMoves = [];
  const rail = { parentElement: studio, scrollHeight: 950, clientHeight: 570,
    getBoundingClientRect: () => ({ top: 120, bottom: 690 }), scrollBy: ({ top }) => railMoves.push(top) };
  reveal({ ...field(710, true), parentElement: rail });
  assert.deepEqual(railMoves, [55], 'wrapped rail labels scroll inside the rail');
  assert.equal(moves.length, 3, 'revealing the rail does not displace the wage field');
}

async function timing() {
  const length = (hire, count, gap) => {
    let elapsed = 0;
    for (let i = 1; i <= count; i++) {
      elapsed += gap;
      elapsed += cueDuration(hire, i, elapsed, 2500);
    }
    return elapsed;
  };
  assert.equal(length(true, 13, 500), 95000);
  assert.equal(length(true, 13, 2600), 98800, 'slow screens use only the normal five-second reading time');
  assert.equal(length(false, 9, 500), 60000);
  assert.equal(length(false, 10, 1800), 73000);
  assert.equal(cueDuration(true, 2, 16000, 8200), 8200, 'speech can always take longer');
  const realNow = Date.now;
  const title = words('Look here.', 'Xem ở đây.', 'Lihat di sini.');
  const chapter = words('Check the week', 'Kiểm tra tuần', 'Periksa minggu');
  let ms = 1000;
  Date.now = () => ms;
  try {
    const exercise = async (fault, at = 0) => {
      const desktop = new Kit(loadCase('office.add-an-employee').meta);
      desktop.started = ms;
      const log = [];
      let hoverDelay = 0, replyDelay = 0;
      let toast = true, moved = false, occluded = false, bar = 0, lift = 0;
      const box = (left, top, width, height) => ({ left, top, width, height, right: left + width, bottom: top + height });
      const header = { getBoundingClientRect: () => box(0, 46, 1280, 52) };
      const studio = { getBoundingClientRect: () => box(0, 46, 1280, 674), querySelector: () => header };
      const el = { isConnected: true, getBoundingClientRect: () => box(300, 310, 640, 24),
        checkVisibility: () => true, contains: hit => hit === el, closest: sel => sel === '.pbim.pbgs' ? studio : null,
        childNodes: [{ nodeType: 3, data: 'Sunrise · 2026-12' }] };
      const frames = [];
      const document = {
        querySelector: () => ({ getBoundingClientRect: () => box(0, bar, 1280, 46) }),
        querySelectorAll: () => [], elementFromPoint: () => occluded ? null : el,
        createRange: () => ({ setStart() {}, setEnd() {}, getBoundingClientRect: () => box(300, 310 - lift, 120, 24) }),
        body: { appendChild: f => { f.isConnected = true; frames.push(f); log.push(['outline', ms]); } },
        createElement: () => ({ style: {}, checkVisibility: () => true, remove() { this.isConnected = false; },
          getBoundingClientRect() {
            const { left, top, width, height } = this.style;
            return box(parseFloat(left), parseFloat(top), parseFloat(width), parseFloat(height));
          } }),
      };
      const world = vm.createContext({ document, el, innerWidth: 1280, innerHeight: 720,
        Date: { now: () => ms },
        setTimeout: (resume, delay) => {
          ms += delay;
          if (fault && log.filter(([event]) => event === 'inspect').length === at) {
            if (fault === 'cover') occluded = true;
            if (fault === 'bar') bar = -110;
            if (fault === 'outline') frames[0].isConnected = false;
            if (fault === 'late') ms += 151;
          }
          resume();
        },
        getComputedStyle: frame => {
          assert.match(frame.style.cssText, /border:3px solid #E8590C/);
          log.push(['inspect', ms]);
          return { borderTopStyle: 'solid', borderTopWidth: '3px', borderTopColor: 'rgb(232, 89, 12)' };
        } });
      const evaluate = async (fn, arg) => {
        world.arg = arg;
        return vm.runInContext(`(${fn})(el, arg)`, world);
      };
      const target = { waitFor: async () => {}, evaluate, isEnabled: async () => true,
        evaluateHandle: async (fn, arg) => {
          const handle = await evaluate(fn, arg);
          return { handle, evaluate: async read => read(handle), dispose: async () => {} };
        } };
      desktop.page = {
        evaluate: async (fn, args) => {
          world.args = { ...args, frames: args.frames.map(item => item.handle) };
          const duration = await vm.runInContext(`(${fn})(args)`, world);
          ms += replyDelay;
          return duration;
        },
        locator: () => ({ first: () => ({ waitFor: async () => { if (toast) ms += 250; toast = false; } }) }),
        mouse: {
          move: async (x, y) => { assert.equal(toast, false); moved = true; log.push(['move', ms, x, y]); },
          down: async () => log.push(['press', ms]), up: async () => log.push(['release', ms]),
        },
      };
      desktop.narration = { measure: async sentences => {
        assert.deepEqual(sentences, title, 'wide timing must measure the complete set of voice lines');
        return 7200;
      } };
      desktop.brandCheck = desktop._screenLanguage = async () => {};
      desktop.office = { settle: async (_, options) => {
        if (options?.afterMove) {
          assert.ok(moved);
          lift = 2;
          ms += hoverDelay;
        }
      }, checkOverlays: async () => {} };
      desktop.hold = async duration => { ms += duration; };
      await desktop.step(title, { chapter });
      assert.equal(desktop.cues.length, 0, 'caption waits for the target');
      const action = desktop.tap(target, { text: true });
      if (fault) {
        await assert.rejects(action, /covered|bar moved|outline is missing|Missed/);
        assert.equal(desktop.checks[0].ok, false);
        assert.ok(!log.some(([event]) => event === 'press'));
        return;
      }
      await action;
      const start = desktop.started + 250;
      assert.equal(moved, true);
      assert.equal(frames[0].style.top, '303px', 'outline follows the card after hover');
      assert.deepEqual(log.slice(0, 4), [['move', start, 360, 322], ['outline', start],
        ['inspect', start + 2660], ['inspect', start + 6460]]);
      assert.deepEqual(log.slice(-2), [['press', start + 7120], ['release', start + 7600]]);
      assert.equal(desktop.cues[0].end, 7.85);
      assert.ok(desktop.checks[0].ok);
      assert.equal(frames[0].isConnected, false);
      ms += 4000; // A real page change must not lengthen the previous caption.
      await desktop.step(title, { chapter });
      await desktop.highlight(target, { also: [target], preoutline: true });
      assert.equal(desktop.cues[1].start, 11.85);
      assert.deepEqual(desktop.chapters.map(c => c.start), [0, 11.85]);
      assert.equal(frames.length, 3);
      assert.ok(frames.every(frame => !frame.isConnected));
      assert.match(vtt(desktop.cues, 20, 'id'), /00:00:00.250 --> 00:00:07.850/);

      const sales = { label: 'Kinh doanh', getBoundingClientRect: () => box(305, 313, 150, 18) };
      Object.assign(el, {
        options: [{ label: 'Choose' }, sales], selectedOptions: [], style: { height: '40px', maxHeight: '' },
        clientHeight: 24, scrollTop: 0, focus() {}, blur() {}, querySelectorAll: () => el.options,
        getAttribute: () => null, removeAttribute: () => { el.size = 0; },
      });
      const openedAt = ms;
      target.selectOption = async ({ label }) => {
        assert.equal(label, sales.label);
        assert.equal(el.size, 2);
        assert.equal(ms - openedAt, 1140, 'choose at 15% of the caption');
        assert.ok(frames.at(-1).isConnected, 'show the real list before picking');
        el.selectedOptions = [sales];
      };
      await desktop.step(title);
      await desktop.choose(target, sales.label);
      assert.equal(el.selectedOptions[0], sales);
      assert.equal(el.size, 0);
      assert.equal(el.style.height, '40px');
      assert.deepEqual(log.slice(-2), [['inspect', openedAt + 2660], ['inspect', openedAt + 6460]]);

      const typingAt = ms;
      log.length = 0;
      await desktop.step(title);
      await desktop.tap(target, {
        also: [target], preoutline: true,
        beforeMove: async () => {
          assert.ok(frames.slice(-2).every(frame => frame.isConnected));
          log.push(['type', ms]);
          ms += 400;
        },
      });
      assert.deepEqual(log.map(([event, time]) => [event, time - typingAt]), [
        ['outline', 0], ['outline', 0], ['type', 0], ['move', 400],
        ['inspect', 2660], ['inspect', 2660],
        ['inspect', 6460], ['inspect', 6460], ['inspect', 6460],
        ['press', 7120], ['release', 7600],
      ]);

      // A slow hover precedes the caption. A late reply cannot invalidate
      // an on-time inspection in the browser, even for a second target.
      log.length = 0;
      const waitingAt = ms;
      desktop.lastPoint = undefined;
      hoverDelay = 3000;
      replyDelay = 500;
      const other = { ...target, waitFor: async () => { ms += 700; },
        evaluate: async (fn, secondary) => {
          assert.equal(fn, revealTarget);
          assert.equal(secondary, true);
        } };
      await desktop.step(title);
      await desktop.tap(target, { also: [other] });
      const readyAt = waitingAt + 3700;
      assert.equal(desktop.cues.at(-1).start, (readyAt - desktop.started) / 1000);
      assert.deepEqual(log.slice(1, 7), [
        ['outline', readyAt], ['outline', readyAt], ['inspect', readyAt + 2660],
        ['inspect', readyAt + 2660], ['inspect', readyAt + 6460], ['inspect', readyAt + 6460],
      ]);
      assert.deepEqual(log.slice(-2), [['press', readyAt + 7120], ['release', readyAt + 7600]]);

      // Wage entry, layout and pointer movement together take 3 seconds.
      // Both checks must be at their exact fractions of the published slot.
      const slowStart = ms;
      hoverDelay = 1700;
      log.length = 0;
      await desktop.step(title);
      await desktop.tap(target, { also: [target], preoutline: true, beforeMove: async () => { ms += 1300; } });
      const slow = desktop.cues.at(-1);
      assert.equal(slow.start, (slowStart - desktop.started) / 1000);
      assert.equal(slow.end, (slowStart + 10000 - desktop.started) / 1000);
      assert.deepEqual(log.filter(([event]) => event === 'inspect').slice(0, 4).map(([, time]) => time - slowStart),
        [3500, 3500, 8500, 8500]);
      assert.deepEqual(log.slice(-2), [['press', slowStart + 9520], ['release', slowStart + 10000]]);

      // The overtime drawer closes inside the reserved notification area.
      log.length = 0;
      target.focus = async () => log.push(['focus', ms]);
      target.press = async key => log.push([key, ms]);
      await desktop.step(title);
      await desktop.tap(target, { keyboard: true });
      assert.deepEqual(log.map(([event]) => event), ['focus', 'outline', 'inspect', 'inspect', 'inspect', 'Enter']);

      // The native Change dates modal is above all body-level outlines.
      desktop.meta = loadCase('office.cancel-approved-leave').meta;
      const modalFrames = [];
      const modal = { appendChild(frame) { frame.isConnected = true; modalFrames.push(frame); } };
      el.closest = selector => selector === 'dialog.pbto-modal[open]' ? modal : null;
      target.boundingBox = async () => el.getBoundingClientRect();
      await desktop.step(title);
      await desktop.highlight(target, { park: true });
      assert.equal(modalFrames.length, 1);
      assert.equal(modalFrames[0].isConnected, false);

      // Hiring in Indonesian: the third row fits after focus, but the
      // five-pixel outline would end at y=721 in a 720px recording.
      log.length = 0;
      desktop.meta = loadCase('office.turn-a-candidate-down').meta;
      let bottom = 600;
      const drawer = { clientHeight: 720, scrollHeight: 1400,
        getBoundingClientRect: () => box(760, 0, 520, 720),
        scrollBy({ top, behavior }) {
          assert.equal(behavior, 'instant');
          bottom -= Math.min(top, 48);
          log.push(['drawer', ms]);
        } };
      const style = world.getComputedStyle;
      world.getComputedStyle = node => node === drawer ? { overflowY: 'auto' } : style(node);
      el.closest = () => null;
      el.parentElement = drawer;
      el.getBoundingClientRect = () => box(880, bottom - 34, 165, 34);
      target.focus = async () => { bottom = 716; log.push(['focus', ms]); };
      await desktop.step(title);
      await desktop.tap(target, { keyboard: true });
      assert.equal(bottom, 668);
      assert.deepEqual(log.map(([event]) => event), ['focus', 'drawer', 'outline', 'inspect', 'inspect', 'inspect', 'Enter']);
    };
    await exercise();
    for (const fault of ['cover', 'bar', 'outline', 'late']) {
      await exercise(fault, 0);
      await exercise(fault, 1);
    }
  } finally {
    Date.now = realNow;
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

async function overlays(key) {
  const origin = new URL(cfg.base).origin;
  const scripts = [];
  await installOfficeHelpers({ addInitScript: async (script, args) => scripts.push({ script, args }) }, origin, key);
  const clock = key === 'office.fix-a-clock-time';
  const undo = 'o_notification pbaf-undo-toast-12 o_notification_fade-enter-active';
  for (const className of ['lrn-welcome', 'lrn-fh-hint', 'lrn-hmoment first', 'lrn-fieldcard in',
    'lrn-hmoment milestone', 'lrn-coach', 'lrn-scoverlay', 'o_tour_pointer', 'o_notification d-flex',
    'o_notification pbaf-undo-toast-12-other', ...(clock ? [] : [undo])]) {
    const page = new EventEmitter();
    const office = new Office(page, meta, cfg.langs.en);
    let inspect, visible = false;
    const element = name => ({
      textContent: '', className: name, classList: { contains: token => name.split(' ').includes(token) },
      querySelector: () => null,
      checkVisibility: () => name !== className || visible,
      getBoundingClientRect: () => ({ width: 80, height: 40, left: 10, top: 10, right: 90, bottom: 50 }),
    });
    // The plain success notification has no action button and stays allowed.
    let elements = ['lrn-fab', 'lrn-i', 'o_notification', className].map(element);
    // Undo may coexist with a real release or tour. It must never mask one.
    if (clock) elements.unshift(element(undo));
    if (key === 'office.give-someone-access') {
      const buttons = [{ textContent: 'Xem yêu cầu' }];
      elements.unshift({ ...element('o_notification approval'), querySelectorAll: () => buttons,
        querySelector: sel => sel === '.o_notification_content' ? { textContent: 'Đã gửi phê duyệt.' } : buttons[0] });
    }
    if (key === 'office.change-a-manager') {
      const buttons = [{ textContent: 'Hoàn tác' }];
      elements.unshift({ ...element('o_notification move'), textContent: 'Lan Nguyen → Hoa Pham',
        querySelectorAll: () => buttons, querySelector: () => buttons[0] });
    }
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
          (sel === '.o_notification:has(.o_notification_buttons)' && el.className.startsWith('o_notification ')))) };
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

function pointerTarget(box, icons = [], lines = [], neighbour = () => null) {
  const rect = ({ x, y, width, height }) => ({ left: x, top: y, width, height, right: x + width, bottom: y + height });
  const el = { getBoundingClientRect: () => rect(box), clientLeft: 1, clientTop: 1, contains: hit => hit === el };
  const document = {
    querySelectorAll: selector => selector.includes('lrn-i') ? icons.map(r => ({ getClientRects: () => [rect(r)] })) : [{}],
    createRange: () => ({ selectNodeContents() {}, getClientRects: () => lines.map(rect) }),
    createTreeWalker: () => {
      const nodes = [{ data: 'label', parentElement: { closest: () => null } }];
      return { nextNode: () => nodes.pop() };
    },
    elementFromPoint: (x, y) => x >= box.x && x < box.x + box.width && y >= box.y && y < box.y + box.height
      ? el : neighbour(x, y),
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

  // Time opens with the pointer parked in the header. The tab icon is
  // 14px wide and only 7px from text that triggers Learn on hover.
  for (const widths of [[70, 50, 78], [90, 34, 95]]) {
    let left = 280;
    const tabs = widths.map(width => {
      const icon = { x: left, y: 204, width: 14, height: 14 };
      const label = { x: left + 21, y: 203, width, height: 16 };
      left += width + 49;
      return { icon, label };
    });
    const labels = tabs.map(tab => tab.label);
    for (const { icon } of tabs) {
      desktop.lastPoint = { x: 180, y: 22 };
      path.length = 0;
      path.push([180, 22]);
      assert.ok(await desktop.moveOfficePointer(pointerTarget(icon, [], labels)));
      assert.deepEqual(path.at(-1), [icon.x + 7, icon.y + 7]);
      for (const r of labels) {
        assert.ok(path.every(([x, y]) => x < r.x || x >= r.x + r.width || y < r.y || y >= r.y + r.height));
      }
    }
  }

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

  // A centre click would open help. Return a safe point on the control.
  icon.x = 845;
  const clicked = await desktop.moveOfficePointer(targetRow);
  assert.ok(clicked && (Math.abs(clicked.x - 114) > 12 || Math.abs(clicked.y - 18) > 12));
  await desktop.moveOfficePointer(targetRow, { beside: true });
  assert.ok(desktop.lastPoint.x < row.x || desktop.lastPoint.x > row.x + row.width);
  const avatar = { closest: selector => selector.includes('img') ? avatar : null };
  const name = pointerTarget(row, [], [], x => x < row.x ? avatar : null);
  await desktop.moveOfficePointer(name, { beside: true });
  assert.ok(desktop.lastPoint.x > row.x + row.width, 'keep the dot off the avatar beside the name');
}

async function leaveLayout() {
  const { meta: leave, measureCard, run } = loadCase('office.approve-leave');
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
    let open = true, folded = false, focused = true;
    const toggle = { blur: async () => { focused = false; }, getAttribute: async () => String(open), press: async key => { assert.equal(key, 'Enter'); open = false; } };
    const row = { filter() { return this; }, evaluate: async fn => {
      if (fn !== measureCard) return;
      assert.equal(open, false);
      assert.equal(focused, false);
      return narrow && !folded ? { width: 390, problems: ['too narrow'] } : { width: 620, problems: [] };
    } };
    const fold = { isVisible: async () => !folded, press: async key => { assert.equal(key, 'Enter'); folded = true; } };
    const page = { getByText: () => ({}), locator: selector => {
      if (selector.includes('wf-leave-queue')) return page;
      if (selector === '.q-card') return row;
      if (selector.includes('wf-leave-filters')) return toggle;
      if (selector.includes('pbms-dock__x')) return fold;
      if (selector.includes('pbms-dock__strip')) return { blur: async () => {} };
      return { waitFor: async () => assert.ok(selector.includes('is-collapsed') ? folded : !open) };
    } };
    await leave.prepare({ page, settle: async el => assert.equal(el, row) });
    assert.equal(folded, narrow);
  }

  const date = new Date(isoDate());
  date.setUTCMonth(date.getUTCMonth() + 1, 15);
  while (date.getUTCDay() !== 4) date.setUTCDate(date.getUTCDate() + 1);
  const iso = date.toISOString().slice(0, 10);
  const fields = { '.st': 'Waiting for approval', '.tchip': 'Sick leave', '.r2 .span': printedDay(iso, 'en'),
    '.dur': '1 day', '.acts > button.primary': 'Approve', '.acts > button.bad': 'Refuse', '.pbto-empty > .t': 'Queue clear' };
  const cues = [], checks = [], clicks = [];
  const target = selector => ({
    selector, locator: target, filter() { return this; }, waitFor: async () => {}, count: async () => 0,
    isVisible: async () => selector.includes('.pbms-dock__clear'),
    evaluate: async () => ({ width: 620, problems: [] }),
  });
  await run({
    page: { locator: target, getByText: target },
    office: { labels: async (_, labels) => labels,
      action: async (_, method, click) => {
        assert.equal(method, 'act');
        await click();
        return { id: 7, ok: true, state: 'validate' };
      },
      call: async () => [{ employee_id: [3, 'Lan Nguyen'], state: 'validate',
        request_date_from: iso, request_date_to: iso, number_of_days: 1 }] },
    text: async el => fields[el.selector], highlight: async () => {},
    step: async (title, { chapter }) => cues.push({ title, chapter }),
    tap: async el => clicks.push([cues.length, el.selector]),
    check: async (label, verify) => { checks.push(label); assert.ok(await verify()); return true; },
  }, { lang: 'en', t: en => en });
  assert.equal(cues.length, 10);
  assert.equal(cues.filter(c => c.chapter).length, 4);
  for (const [lang, action] of Object.entries(words('Approve', 'Phê duyệt', 'Setujui'))) {
    const text = screenWords(cues[8].title, lang);
    assert.ok(Object.values(text).every(line => line.includes(action)));
  }
  assert.deepEqual(clicks, [[9, '.acts > button.primary']]);
  assert.equal(checks.filter(label => label.startsWith('Readable leave card')).length, 3);
  assert.match(checks.at(-1), /Approved request belongs to Lan/);
}

async function weeklyClose() {
  const close = loadCase('office.close-the-time');
  const days = Array.from({ length: 7 }, (_, i) => ({
    iso: nextWeekday(i + 1, -1), sublabel: (14 + i) + ' Dec', locked: false, is_future: false,
  }));
  const checklist = ['ot', 'corrections', 'flags', 'locks'].map(key => ({ key, done: key !== 'locks' }));
  const week = { days, week_no: 51, can_manage_locks: true, can_lock: true, stats: { clean: 15 },
    flagged_total: 0, handoff: { regular: 120, overtime: 0, bonus: 0 }, checklist };
  const exercise = async (lang, stale = false, outstanding = false) => {
    const t = (en, vi, id) => words(en, vi, id)[lang];
    const cues = [], targets = [];
    let loaded = false;
    const target = selector => ({
      selector, locator: child => target(selector + ' ' + child), nth: i => target(selector + '#' + i),
      filter({ hasText }) {
        assert.match('Chốt tuần 51', hasText);
        assert.doesNotMatch('Chốt tuần 52', hasText);
        return this;
      },
      async evaluateAll(read) {
        assert.ok(loaded);
        return read(days.map(day => ({ title: (stale ? '21 Dec' : day.sublabel) + ' · open' })));
      },
      waitFor: async () => {}, isEnabled: async () => true,
      press: async key => assert.equal(key, 'Enter'), blur: async () => {},
      count: async () => selector.endsWith('.is-locked') ? 7 : 4,
    });
    const kit = {
      page: { locator: target },
      office: {
        labels: async (_, labels) => labels,
        action: async (_, method, click) => {
          await click();
          if (method === 'lock_days') {
            assert.ok(!outstanding);
            return { locked: days.map(d => d.iso) };
          }
          return outstanding ? { ...week, checklist: checklist.map(item =>
            item.key === 'corrections' ? { ...item, done: false } : item) } : week;
        },
        settle: async number => { assert.match(number.selector, /pbmc-title/); loaded = true; },
        call: async () => ({ checklist: checklist.map(item => ({ ...item, done: true })), days: days.map(d => ({ ...d, locked: true })), all_locked: true }),
      },
      step: async title => cues.push(title), tap: async el => targets.push([el.selector]),
      highlight: async (el, { also = [] } = {}) => targets.push([el, ...also].map(t => t.selector)),
      text: async ({ selector }) => {
        if (selector.endsWith('pbmc-title')) return t('Close week 51', 'Chốt tuần 51', 'Tutup minggu 51');
        if (selector.includes('pbmc-empty')) return t('This week is clean.', 'Tuần này không có vấn đề cần xử lý.',
          'Tidak ada masalah minggu ini.');
        if (selector.endsWith('pbmc-chk#0')) return t('Overtime all decided', 'Đã xử lý tất cả yêu cầu làm thêm giờ',
          'Semua pengajuan lembur sudah diproses');
        if (selector.endsWith('pbmc-chk#1')) return t('Corrections all decided', 'Đã xử lý tất cả yêu cầu sửa giờ chấm công',
          'Semua koreksi absensi sudah diproses');
        if (selector.includes('wf-close-locked')) return t('Week locked', 'Đã khóa tuần', 'Minggu sudah dikunci');
        return '120.0';
      },
      check: async (_, check) => assert.ok(await check()),
    };
    const run = close.run(kit, { lang, t });
    if (outstanding) {
      await assert.rejects(run, /Only the locks/);
      assert.equal(cues.length, 2);
      return;
    }
    if (stale) {
      await assert.rejects(run, assert.AssertionError);
      assert.equal(cues.length, 2, 'old day chips must stop the case before the next caption');
      return;
    }
    await run;
    assert.equal(cues.length, 10);
    assert.equal(targets.length, cues.length);
    assert.match(cues[0].vi, /Chốt kỳ/);
    assert.match(cues[1].en, /left arrow/);
    assert.match(cues[2].vi, /Chốt tuần/);
    assert.match(targets[3][0], /pbmc-empty > b$/);
    assert.match(targets[3][1], /pbmc-pill--green$/);
    assert.match(cues[4].en, /120 hours/);
    assert.match(cues[6].vi, /làm thêm giờ/);
    const state = t('Week locked', 'Đã khóa tuần', 'Minggu sudah dikunci');
    assert.ok(Object.values(screenWords(cues[9], lang)).every(line => line.includes(state)));
    assert.match(cues[7].en, /unlocked/);
    assert.match(targets[5][0], /pbmc-tot#1$/);
    assert.match(targets[5][1], /pbmc-tot#2$/);
    assert.match(targets[7][0], /pbmc-chk#3$/);
    assert.match(targets[7][1], /wfctx-weeklabel/);
  };
  for (const lang of cfg.languages) await exercise(lang);
  await exercise('en', true);
  await exercise('vi', false, true);
}

async function payrollLanguages() {
  const pay = loadCase('office.run-a-pay-run');
  const month = isoDate().slice(0, 7);
  for (const [lang, gross, deductions, net, submit, openWeeks = true] of [
    ['en', 'Gross', 'Deductions', 'Net pay', 'Submit for approval'],
    ['vi', 'Tổng thu nhập', 'Khấu trừ', 'Thực nhận', 'Gửi để phê duyệt'],
    ['id', 'Gaji bruto', 'Potongan', 'Gaji bersih', 'Ajukan untuk disetujui'],
    ['en', 'Gross', 'Deductions', 'Net pay', 'Submit for approval', false],
  ]) {
    const name = pay.payRunName(lang);
    assert.ok(!name.includes(month));
    const office = new Office(new EventEmitter(), pay.meta, cfg.langs[lang]);
    office.lang = lang;
    const labels = [gross, deductions, net, submit];
    const t = (en, vi, id) => words(en, vi, id)[lang];
    const taps = [], cues = [], amounts = t(['₫57.1M', '₫6.9M'], ['₫57,1 triệu', '₫6,9 triệu'], ['₫57.1 jt', '₫6.9 jt']);
    const target = selector => ({
      selector, waitFor: async () => {
        if (selector.endsWith('.who')) assert.ok(submitted, 'must wait for submission before looking for Bao Do');
      }, getAttribute: async () => '42', count: async () => selector.endsWith('.wk') && openWeeks ? 1 : 0,
      locator: child => target(selector + ' ' + child), nth: i => target(selector + '#' + i),
      filter(options) { if (options.hasText) assert.equal(options.hasText, 'Bao Do'); return this; },
      textContent: async () => '  ' + labels.shift() + '  ',
    });
    office.call = async () => ({ lanes: { approval_pending: { rows: [{
      id: 42, name, month, state: 'approval_pending', employees: 3, net: 50155500,
      balance_ok: true, approval: { with: 'Bao Do', blocked: false },
    }] } } });
    let submitted = false;
    office.action = async (model, method, click) => {
      assert.equal(model + '.' + method, 'hr.payslip.run.action_approval_submit');
      await click();
      assert.equal(taps.length, 2);
      submitted = true;
    };
    // The refreshed board lives in the same document.
    const page = { locator: target, getByText: target, getByRole: target };
    const kit = { page, office, step: async title => cues.push(screenWords(title, lang)), highlight: async (el, options) => {
      if (el.selector.endsWith('.pbr-lh-t')) assert.match(options.pointAt.selector, /pbr-lh-n$/);
      if (el.selector.endsWith('.pbr-pd')) assert.equal(options.text, true);
      if (el.selector.endsWith('.pbr-sub')) assert.equal(options.text, 'count');
      if (el.selector.endsWith('#0')) assert.match(options.also[0].selector, /\.f:not\(\.net\)#1$/);
      if (el.selector.endsWith('.full')) assert.match(options.also[0].selector, /pbr-chk:not\(\.bad\)$/);
      if (el.selector.endsWith('.who')) assert.ok(submitted && options.preoutline && options.text);
    },
      tap: async (el, options) => {
        if (el.selector.endsWith('.pbr-nm')) assert.equal(options.text, true);
        taps.push(el.selector);
      }, check: async (_, check) => assert.equal(await check(), true),
      text: async ({ selector }) => {
        if (selector.endsWith('.v')) return amounts.shift();
        if (selector.endsWith('.full')) return t('₫50,155,500 VND', '₫50.155.500 VND', '₫50.155.500 VND');
        if (selector.endsWith('.who')) return 'Bao Do';
        return '3';
      },
    };
    await pay.run(kit, { lang, t });
    for (const [step, label] of [[6, gross], [6, deductions], [7, net], [openWeeks ? 9 : 8, submit]]) {
      for (const sentence of Object.values(cues[step - 1])) assert.ok(sentence.includes(label));
    }
    if (lang === 'en') assert.match(cues[5].id, /Gross dan Deductions/);
    assert.equal(taps.length, 2);
    assert.match(taps[1], /\.pf > button\.pbr-btn\.primary$/);
    assert.equal(cues.length, openWeeks ? 10 : 9);
    assert.equal(cues[7].en.includes('open weeks'), openWeeks);
    assert.equal(labels.length + amounts.length, 0);
  }
}

async function hireConfirmation() {
  const { run, verifyHire } = loadCase('office.add-an-employee');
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
  // Exercise the case as well as the saved records. Each action still gets
  // its own caption and real target, even when two explanations are combined.
  const cues = [], chapters = [], targets = [], reads = [], welcome = [];
  const railTitle = words('Welcome & first day', 'Chào đón và ngày đầu tiên', 'Sambutan dan hari pertama');
  const target = selector => ({
    selector, locator: child => target(selector + ' ' + child), nth: i => target(selector + '#' + i),
    filter() { return this; }, and() { return this; }, getByRole: (role, { name }) => target(role + ' ' + name),
    getAttribute: async attr => { reads.push([selector, attr]); return 'true'; },
    evaluate: async fn => assert.equal(fn, revealTarget),
    blur: async () => welcome.push('blur'), waitFor: async () => {}, isEnabled: async () => true,
    allInnerTexts: async () => selector.includes('nh-example') ? ['Basic salary', 'Lunch allowance'] : [notice],
  });
  const mark = (el, { also = [] } = {}) => {
    assert.equal(targets.length + 1, cues.length);
    targets.push([el, ...also].map(item => item.selector));
  };
  let saved = false;
  await run({
    page: { locator: target, getByRole: target, getByText: target },
    office: { ...office,
      labels: async (el, labels) => el.selector.includes('nh-rail') ? railTitle : labels,
      settle: async el => { if (el.selector === 'radio Not yet') welcome.push('settle'); },
      action: async (model, method, click) => {
        assert.equal(model + '.' + method, 'pb.new.hire.send');
        await click();
        return { ...result, applied: true };
      } },
    step: async (title, { chapter }) => { cues.push(title); if (chapter) chapters.push(chapter); },
    value: async ({ selector }) => {
      reads.push([selector, 'value']);
      return selector.endsWith('date_start') ? isoDate() : selector.endsWith('payroll_country') ? 'VN' : '';
    },
    text: async ({ selector }) => selector.includes('nh-send') ? 'Add Linh' :
      selector.endsWith('h1') ? 'Linh Vu is added' : 'Sunrise monthly pay',
    hold: async ms => assert.ok(ms >= 1000),
    fill: el => mark(el), choose: el => mark(el),
    moveOfficePointer: async (el, options) => {
      assert.match(el.selector, /nh-step-pay/);
      assert.ok(options.beside);
      welcome.push('point');
    },
    typeValue: async (el, amount) => {
      assert.equal(el.selector, targets[6][1]);
      welcome.push(amount);
    },
    tap: async (el, options) => {
      mark(el, options);
      if (el.selector.includes('nh-rail')) {
        assert.ok(options.preoutline);
        await options.beforeMove();
        welcome.push('click');
      }
    },
    highlight: (el, options) => {
      mark(el, options);
      if (el.selector === 'radio Not yet' && options.preoutline) welcome.push('outline');
    },
    check: async (_, verify) => { saved = await verify(); return saved; },
  }, { t: en => en });
  assert.ok(saved);
  assert.equal(cues.length, 13);
  assert.equal(chapters.length, 5);
  assert.deepEqual(reads.map(([selector]) => selector), ['#pbnh-f-date_start', '#pbnh-f-work_email',
    '#pbnh-f-payroll_country', 'radio', 'radio Not yet', 'switch Prepare the contract letter']);
  for (const i of [2, 6, 10]) assert.match(targets[i - 1][0], /pbgs-nav/);
  assert.match(targets[6][0], /nh-rail.*pbgs-step#5$/);
  assert.match(targets[6][1], /nh-step-pay.*input$/);
  assert.deepEqual(welcome, ['point', '18000000', 'blur', 'click', 'settle', 'outline']);
  for (const screen of ['en', 'vi']) {
    const lines = screenWords(cues[6], screen);
    for (const [lang, instruction] of Object.entries({ en: 'Then open', vi: 'Sau đó mở', id: 'Lalu buka' })) {
      assert.ok(lines[lang].endsWith(`${instruction} ${railTitle[screen]}.`));
    }
  }
  assert.match(targets[7][0], /radio Not yet/);
  assert.match(cues[11].en, /Click .*Add Linh/);
  assert.match(cues[12].vi, /chưa tạo tài khoản đăng nhập/);
  assert.match(targets[8][0], /switch Prepare/);
  assert.match(targets[8][1], /pbnh-row-t/);
  assert.equal(targets[10].length, 2);
  assert.match(targets[11][0], /nh-send/);
  assert.match(targets[12][0], /h1$/);
  assert.match(targets[12][1], /role="alert"/);
  assert.match(cues[12].en, /without a sign-in/);
  assert.match(cues[12].vi, /Quyền truy cập/);
  assert.match(cues[12].id, /tanpa akun masuk/);
  assert.ok(!cfg.brandWord.test(JSON.stringify([cues, chapters])));
  for (const lang of Object.keys(cfg.langs)) {
    const readingMs = cues.reduce((sum, title) => sum + Math.max(5000, minimumMs(screenWords(title, lang), lang)), 0);
    assert.ok(readingMs <= 68000, lang + ' should leave time for typing, speech and screen changes');
  }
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
    await office.settle(target, { afterMove: true });
    assert.ok(ms >= before + 250, 'allow for a hover animation that starts on the next frame');
    before = ms;
    const also = { waitFor: async () => {}, boundingBox: async () => ({ y: ms < before + 180 ? 40 : 80 }) };
    await office.settle(target, { also: [also] });
    assert.ok(ms >= before + 430, 'wait for the second control to finish moving too');
    before = ms;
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
  const active = caseKeys().map(key => loadCase(key).meta).filter(item => !item.parked);
  assert.equal(active.length, 101);
  assert.equal(active.flatMap(item => screenLanguages(item)).length, 232);
  for (const item of active) {
    const wide = item.shape === 'wide' && item.set !== 10;
    assert.deepEqual(screenLanguages(item), wide ? ['en', 'vi'] : cfg.languages);
    assert.deepEqual(screenLanguages(item, 'id'), wide ? [] : ['id']);
  }
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'hv-office-'));
  try {
    const dir = path.join(root, meta.key, 'en');
    fs.mkdirSync(dir, { recursive: true });
    const previous = ['.mp4', '.silent.mp4', '.en.vtt', '.vi.vtt', '.id.vtt', '.en.mp4', '.vi.mp4', '.id.mp4'];
    for (const ext of previous) fs.writeFileSync(path.join(dir, meta.key + '.en' + ext), 'stale');
    new Kit(meta, { outDir: dir }).failOffice({
      key: meta.key, lang: 'en', shape: 'wide', role: 'office', passed: false, chapters: kit.chapters,
    });
    assert.deepEqual(fs.readdirSync(dir), ['run.json']);
    const failed = JSON.parse(fs.readFileSync(path.join(dir, 'run.json')));
    assert.deepEqual(failed.chapters, kit.chapters);
    assert.equal(failed.passed, false);
    // Even a complete old Indonesian office recording must be excluded.
    for (const lang of ['vi', 'id']) {
      const folder = path.join(root, meta.key, lang);
      fs.mkdirSync(folder, { recursive: true });
      const stem = meta.key + '.' + lang;
      fs.writeFileSync(path.join(folder, 'run.json'), JSON.stringify({
        key: meta.key, lang, shape: 'wide', passed: true, voices: { id: { name: 'Damayanti' } }, captions: cfg.languages,
      }));
      for (const ext of ['.id.mp4', '.en.vtt', '.vi.vtt', '.id.vtt']) fs.writeFileSync(path.join(folder, stem + ext), 'test');
    }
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
        assert.deepEqual(Object.keys(entry.langs), ['vi']);
        assert.deepEqual(entry.langs.vi.voices, ['id']);
        assert.deepEqual(entry.langs.vi.captions, cfg.languages);
      }
    }
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
}

async function runOneRegressions() {
  // The initial exception list can finish during the previous-week caption.
  const page = new EventEmitter();
  const office = new Office(page, meta, cfg.langs.vi);
  const old = nextWeekday(1, 0), start = nextWeekday(1, -1), end = nextWeekday(7, -1);
  const reply = args => ({
    url: () => cfg.base + '/web/dataset/call_kw/pb.attendance.flow/get_control_data',
    request: () => ({ postDataJSON: () => ({ params: { args } }) }),
    ok: () => true, json: async () => ({ result: { window: { from: args[0], to: args[1] } } }),
  });
  page.waitForResponse = async matches => [reply([old, nextWeekday(7, 0)]), reply([start, end, false, false])].find(matches);
  const week = await office.action('pb.attendance.flow', 'get_control_data', async () => {},
    ([from, to]) => from === start && to === end);
  assert.deepEqual(week.window, { from: start, to: end });

  // Replay the real roster captions with an empty week and three drafts.
  // Allow eight seconds of loading per cue, more than the run-one average.
  const plan = loadCase('office.plan-shifts');
  for (const lang of ['en', 'vi']) {
    const monday = nextWeekday(1);
    const titles = [], chapters = [], actions = [];
    const locator = selector => ({
      selector, locator, first() { return this; }, filter() { return this; },
      waitFor: async () => {}, count: async () => 0,
    });
    const t = (en, vi) => lang === 'vi' ? vi : en;
    await plan.run({
      page: { locator },
      text: async el => ({ b: '0', '.pbsc-badge': '3', '.pbsc-date-scroll > span': monday })[el.selector] || t('Week', 'Tuần'),
      step: async (title, { chapter } = {}) => {
        titles.push(screenWords(title, lang));
        if (chapter) chapters.push(chapter);
      },
      tap: async () => {}, highlight: async () => {},
      check: async (_, check) => assert.ok(await check()),
      office: {
        settle: async () => {},
        action: async (_, method, perform, match) => {
          actions.push(method);
          await perform();
          if (match) assert.ok(match([monday]));
          return { week_start: monday, published: 3, portal: 3, no_channel: 0 };
        },
        call: async () => ['Lan Nguyen', 'Mai Le', 'Minh Tran'].map(name => ({
          employee_id: [1, name], state: 'published', planned_hours: 8, ack_state: 'pending',
        })),
      },
    }, { t });
    assert.deepEqual(actions, ['get_schedule_data', ...Array(3).fill('quick_create_shift'), 'publish_shifts_notified']);
    assert.equal(chapters.length, 3);
    assert.equal(titles.length, 9);
    for (const delay of [0, 8000]) {
      let elapsed = 0;
      for (const [index, title] of titles.entries()) {
        elapsed += delay;
        const minimum = minimumMs(title, lang, 4000);
        const slot = cueDuration(false, index + 1, elapsed, minimum, plan.meta.readingFloor);
        assert.ok(slot >= minimum);
        elapsed += slot;
      }
      assert.ok(elapsed >= 60000 && elapsed <= 120000, `Roster took ${elapsed} ms`);
    }
  }

  const { checkDelivery } = loadCase('office.send-payslips');
  const stopped = { state: 'pending', block_reason: 'Unable to find Wkhtmltopdf', lines: [], sent: 0, failed: 0, skipped: 0, held: 0 };
  const pending = { ...stopped, block_reason: '' };
  const queued = { ...pending, state: 'done', sent: 3 };
  assert.throws(() => checkDelivery(stopped), /wkhtmltopdf/);
  assert.throws(() => checkDelivery({ ...pending, lines: [{ error: 'PDF encryption unavailable' }] }), /PyPDF2/);
  assert.throws(() => checkDelivery(pending), /approval request/);
  assert.throws(() => checkDelivery({ ...queued, sent: 2, failed: 1 }), /three queued/);
  checkDelivery(queued);

  // Exercise the real send notification and status without a web client.
  const source = fs.readFileSync(path.join(__dirname, '../../../pb_pay_delivery/static/src/js/pb_pay_delivery.js'), 'utf8');
  const Delivery = vm.runInNewContext(source.slice(source.indexOf('const MODEL ='), source.lastIndexOf('registry.category')).replace('export class', 'class') +
    '\nPbPayDelivery', { Component: class {}, _t: text => text });
  for (const delivery of [stopped, pending, queued]) {
    const view = new Delivery();
    view.state = { data: { delivery }, runId: 1 };
    view.orm = { call: async () => delivery };
    view.load = async () => {};
    const messages = [];
    view.notif = { add: (text, options) => messages.push([text, options.type]) };
    await view.send(false);
    assert.equal(view.delivery.state, delivery.state);
    assert.equal(view.deliveryRoute.state, delivery === stopped ? 'blocked' : delivery.state);
    assert.equal(messages.length, 1);
    assert.equal(messages[0][1], delivery === stopped ? 'danger' : 'success');
    assert.match(messages[0][0], delivery === stopped ? /stopped/ : delivery === pending ? /approval/ : /queued/);
  }
}

async function newOfficeStories() {
  const { cues } = require('../office-story');
  const stories = keys.map(key => loadCase(key).meta).filter(item => item.set === 6);
  assert.equal(stories.length, 6);
  const pay = keys.map(key => loadCase(key).meta).filter(item => item.set === 7);
  assert.equal(pay.length, 10);
  assert.equal(new Set(pay.map(item => item.hub.lens)).size, 9);
  for (const item of pay) {
    assert.equal(item.variant, item.key === 'office.download-the-bank-file' ? 'bank' : 'main');
    assert.equal(item.hub.key, 'pay');
    assert.equal(item.shape, 'wide');
    assert.equal(item.group, 'Back office');
    for (const lang of ['en', 'vi', 'id']) {
      assert.ok(item.title[lang] && item.ask[lang].length >= 2);
    }
  }
  assert.doesNotMatch(fs.readFileSync(path.join(__dirname, '../pay-story.js'), 'utf8'), cfg.brandWord);
  assert.doesNotMatch(fs.readFileSync(path.join(__dirname, '../time-story.js'), 'utf8'), cfg.brandWord);
  const time = keys.map(key => loadCase(key).meta).filter(item => item.set === 8);
  assert.equal(time.length, 10);
  assert.ok(time.every(item => item.workforceLens && item.variant === 'main'));
  const people = keys.map(key => loadCase(key).meta).filter(item => item.set === 9);
  assert.equal(people.length, 10);
  assert.ok(people.every(item => item.hub.key === 'people' && item.variant === 'main'));
  assert.doesNotMatch(fs.readFileSync(path.join(__dirname, '../people-story.js'), 'utf8'), cfg.brandWord);
  for (const item of [...stories, ...pay, ...time, ...people]) {
    assert.ok(item.ready && item.login === 'hoa@sunrise.example');
    const saved = officeStorage('http://localhost', item.workforceLens, item).origins[0].localStorage;
    const storage = Object.fromEntries(saved.map(({ name, value }) => [name, value]));
    if (item.workforceLens) assert.equal(storage['pbms.lens.v1'], item.workforceLens);
    if (item.hub) assert.equal(storage['pbhub.' + item.hub.key + '.lens.v1'], item.hub.lens);
    const script = fs.readFileSync(path.join(__dirname, '../cases', item.key + '.js'), 'utf8');
    assert.doesNotMatch(script, cfg.brandWord);
    assert.match(script, /await kit.check\(/);
  }
  for (const lang of ['en', 'vi']) {
    const name = lang === 'en' ? 'Approve' : 'Duyệt';
    const button = {};
    const actions = [];
    const controls = cues({
      office: { lang, labels: async target => {
        assert.equal(target, button);
        return { [lang]: name };
      } },
      step: async title => actions.push(screenWords(title, lang)),
      tap: async target => actions.push(target),
    });
    await controls.click(button, words('Click @.', 'Bấm @.', 'Klik @.'));
    assert.deepEqual(actions, [words('Click ' + name + '.', 'Bấm ' + name + '.', 'Klik ' + name + '.'), button]);
  }
}

async function test() {
  await newOfficeStories();
  await runOneRegressions();
  scrolling();
  await timing();
  await preferences();
  await overlays('office.plan-shifts');
  await overlays('office.fix-a-clock-time');
  await overlays('office.change-a-manager');
  await overlays('office.give-someone-access');
  await pointerSafety();
  await leaveLayout();
  await weeklyClose();
  await payrollLanguages();
  await hireConfirmation();
  await settling();
  catalog();
  console.log('PASS desktop timing and scrolling, practice scope, preferences, overlays, pointer, leave layout, weekly close, payroll refresh, hire checks, language recovery, settling and catalog');
}
test().catch(error => { console.error(error); process.exitCode = 1; });
