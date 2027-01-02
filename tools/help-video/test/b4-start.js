// Offline regression checks for Hiring and Leave startup.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const { createRequire } = require('node:module');
const { EventEmitter } = require('node:events');
const { test } = require('node:test');
const cfg = require('../config');
const { Office } = require('../office');
const { loadCase } = require('../scenarios');

const request = (path, type = 'xhr') => ({
  url: () => new URL(path, cfg.base).href, resourceType: () => type,
});
const worker = request('/bus/websocket_worker_bundle?v=123', 'script');
const ask = (method, model = 'pb.hiring') =>
  request('/web/dataset/call_kw/' + model + '/' + method + '#' + model + '.' + method);

test('Normal sign-in opens just one backend page and leaves old requests behind', async () => {
  const path = require.resolve('../kit');
  const fromKit = createRequire(path);
  for (const key of ['open-a-role', 'ask-for-a-hiring-request', 'change-who-approves-leave']) {
    const { meta } = loadCase('office.' + key);
    const page = new EventEmitter();
    const context = Object.assign(new EventEmitter(), {route() {}, addInitScript() {}, newPage: () => page});
    const chromium = {launch: async () => ({newContext: () => context})};
    // No browser, account map, output folder or real recording in this test.
    const mocks = {playwright: {chromium}, fs: {mkdirSync() {}, readdirSync: () => []},
      'ffmpeg-static': '', './voice': {}, './cases/common': {pw: () => 'test'}};
    const { Kit } = vm.runInNewContext(fs.readFileSync(path, 'utf8') + '\nmodule.exports',
      {module: {}, URL, require: name => mocks[name] ?? fromKit(name)});
    const kit = new Kit(meta, {lang: 'id'});
    const info = {uid: 7, db: 'hv_demo', username: meta.login, user_context: {lang: 'id_ID'},
      user_companies: {allowed_companies: {1: {id: 1, name: 'DEMO Sunrise Trading'}}}};
    const visits = [], fields = [];
    let current, navigationTimeout;
    page.request = { post: async (url, options) => {
      assert.equal(options.maxRedirects, 0);
      visits.push(new URL(url).pathname);
      return {ok: () => true, json: async () => ({result: info})};
    }};
    page.context = () => context;
    page.goto = async url => {
      assert.equal(navigationTimeout, key === 'change-who-approves-leave' ? 120000 : 45000);
      current = new URL(url);
      visits.push(current.pathname);
      if (current.pathname === '/web/login') {
        assert.equal(current.searchParams.get('db'), 'hv_demo');
        assert.equal(current.searchParams.get('redirect'), '/web/health');
        page.emit('request', request('/unfinished-login-resource', 'script'));
      } else {
        assert.equal(kit.office.pending.size, 0);
        page.emit('request', worker);
      }
    };
    page.url = () => current.href;
    page.setDefaultTimeout = ms => assert.equal(ms, 20000);
    page.setDefaultNavigationTimeout = ms => { navigationTimeout = ms; };
    page.waitForEvent = async () => {};
    page.waitForLoadState = async () => {};
    page.locator = selector => ({
      waitFor() {}, evaluate() {}, getAttribute: () => 'password',
      fill: async value => fields.push(value),
      click: async () => { current = new URL(current.searchParams.get('redirect'), cfg.base); },
      count: () => 0, boundingBox: () => ({x: 1}),
    });
    page.waitForTimeout = ms => new Promise(resolve => setTimeout(resolve, ms));
    page.evaluate = async () => null;
    kit.moveOfficePointer = kit.brandCheck = async () => {};
    kit._record = async () => {
      assert.equal(navigationTimeout, 45000);
      visits.push('ready');
    };
    await kit.start();
    assert.deepEqual(fields, [meta.login, 'test']);
    assert.deepEqual(visits, ['/web/login', '/web/session/get_session_info',
      key === 'change-who-approves-leave' ? '/bizapp/leave-set-up' : '/bizapp/action-pb_hiring_hub',
      '/web/session/get_session_info', 'ready']);
    info.username = 'wrong';
    await assert.rejects(kit.office.open('id'), /practice officer/);
    assert.equal(visits.filter(v => v.startsWith('/bizapp')).length, 1);
    page.request.post = async () => { throw new Error('ECONNREFUSED private headers'); };
    await assert.rejects(kit.office.session(), e => e.message.includes('ECONNREFUSED') && !e.message.includes('private'));
  }
});

test('Background gates and the notification worker cannot hold a stable Hiring screen open', async t => {
  const page = new EventEmitter();
  const office = new Office(page, loadCase('office.open-a-role').meta, cfg.langs.en);
  const earlier = new Office(page, loadCase('office.add-an-employee').meta, cfg.langs.en);
  let now = 0;
  t.mock.method(Date, 'now', () => now);
  page.locator = () => ({count: () => Number(now < 400)});
  page.waitForTimeout = duration => {
    now += duration;
    page.emit('request', ask('can_open'));
    if (now === 650) page.emit('requestfinished', board);
  };
  const target = {waitFor() {}, boundingBox: () => ({x: now < 800 ? 0 : 10})};
  const board = ask('get_board');
  for (const r of [worker, ask('can_open_job_boards'), ask('has_group', 'res.users'), board]) page.emit('request', r);
  assert.equal(earlier.pending.size, 4);
  assert.equal(office.pending.size, 1);
  assert.deepEqual(await office.settle(target), {x: 10});
  assert.ok(now >= 1050 && now < 1200);
  assert.equal(office.pending.size, 0);
  // An unrelated model, a screen read and a save must all still block filming.
  page.waitForTimeout = duration => { now += duration; };
  for (const [r, label] of [[ask('can_open', 'other.model'), 'other.model.can_open'],
    [ask('get_applicants_page'), 'pb.hiring.get_applicants_page'], [ask('act'), 'pb.hiring.act'],
    [request('/web/dataset/call_kw/hr.applicant/web_save?secret=abc'), 'hr.applicant.web_save'],
    [request('/web/image/private-name?secret=abc', 'image'), 'image']]) {
    page.emit('request', r);
    await assert.rejects(office.settle(target), e => e.message.includes('1 requests pending') &&
      e.message.includes(label) && !/secret|private-name/.test(e.message));
    page.emit('requestfailed', r);
  }
  await office.settle(target);
});
