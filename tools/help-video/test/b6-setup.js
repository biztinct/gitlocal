// Run the actual scripts with invented screen replies, then refuse a stale
// result in each. These checks do not start a browser or write to a database.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { caseKeys, loadCase, screenLanguages } = require('../scenarios');
const { brandWord, languages } = require('../config');
const { screenWords, minimumMs } = require('../captions');
const { cueDuration } = require('../office-cue');
const { Office } = require('../office');
const { scene } = require('../setup-story');
const { people, isoDate } = require('../cases/common');
const rows = require('../../../pb_help_videos/data/catalog.json').filter(r => r.order > 81 && r.order <= 91);
const guides = caseKeys().map(loadCase).filter(c => c.meta.set === 12);
const read = file => fs.readFileSync(path.join(__dirname, '..', file), 'utf8');

test('one practice snapshot per language, ten cases in catalogue order', () => {
  assert.equal(guides.length, 10);
  const wrapper = read('record-b6.sh');
  const names = wrapper.split('for name in ')[1].split('\ndo')[0].match(/[a-z]+(?:-[a-z]+)+/g);
  assert.deepEqual(names.map(name => 'office.' + name), rows.map(r => r.key));
  assert.match(wrapper, /node run\.js "office\.\$name" --lang all/);
  const seed = read('seed/b6.sh');
  for (const flag of ['--max-cron-threads=0', '--smtp=127.0.0.1 --smtp-port=1', '--db_port=5544',
    'save_twice "hv_b6_main$suffix"', 'restore "hv_office_seeded$suffix"']) assert.ok(seed.includes(flag));
  for (const row of rows) {
    const { meta } = loadCase(row.key);
    assert.equal(meta.pages[0], '/bizapp/action-' + row.access.menu);
    assert.deepEqual([meta.shape, meta.role, meta.group, meta.variant, meta.login],
      ['wide', 'office', 'Back office', 'main', people.hr.login]);
    assert.deepEqual(screenLanguages(meta), ['en', 'vi']);
    assert.deepEqual(screenLanguages(meta, 'id'), []);
    for (const lang of languages) {
      assert.equal(row.langs[lang].title, meta.title[lang]);
      assert.deepEqual(row.langs[lang].phrases, meta.ask[lang]);
    }
  }
});

test('company rename is accepted only after saving on the same practice company', async () => {
  const company = { id: 7, name: 'DEMO Sunrise Trading East' };
  const info = { db: 'hv_demo', uid: 3, username: people.hr.login, user_companies: { allowed_companies: { 7: company } } };
  const office = Object.assign(Object.create(Office.prototype), {
    meta: loadCase('office.update-company-details-and-logo').meta, rpc: async () => info,
  });
  await assert.rejects(office.session(), /practice officer/);
  office.renamedCompanyId = 7;
  await office.session();
  company.id = 8;
  await assert.rejects(office.session(), /practice officer/);
  company.id = 7;
  office.meta = loadCase('office.give-someone-access').meta;
  await assert.rejects(office.session(), /practice officer/);
});

test('hand-over waits for the replacement People selector before scrolling or starting the first cue', async () => {
  const events = [];
  const old = {
    selectOption(value) { assert.equal(value, 'people'); events.push('change'); },
    scrollIntoViewIfNeeded() { assert.fail('the original selector was removed'); },
  };
  const current = {
    waitFor() {},
    locator: () => ({ textContent: () => 'Con người' }),
    scrollIntoViewIfNeeded() { events.push('scroll'); },
  };
  const page = { locator(s) {
    if (s.includes('ac-tabs')) return { count: () => 7 };
    if (s === '.pbva-studio-scope select') return old;
    assert.equal(s, '.pbva-studio-scope select:has(option[value="people"]:checked)');
    assert.equal(events.at(-1), 'reply');
    return current;
  } };
  const office = {
    lang: 'vi',
    async action(model, method, select, match) {
      assert.deepEqual([model, method], ['pb.access', 'studio_data']);
      await select();
      assert.equal(match(['hiring']), false);
      assert.equal(match(['people']), true);
      events.push('reply');
      return { workspace: 'people', workspaces: [{ key: 'people', label: 'Con người' }] };
    },
    settle(el) { assert.equal(el, current); events.push('settled'); },
  };
  await scene({ page, office,
    step(words) { assert.match(words.vi, /Con người/); events.push('caption'); },
    highlight(el) { assert.equal(el, current); events.push('highlight'); },
  }).category();
  assert.deepEqual(events, ['change', 'reply', 'settled', 'scroll', 'caption', 'highlight']);
});

test('only a populated, visible scheme picker can cover its own busy editor', async () => {
  const { meta } = loadCase('office.set-up-a-pay-scheme');
  assert.match(meta.ready, /\.cs-grid .*\.cs-card-code:text-is\("HV_SUNRISE_VN"\)/);
  let ms = 0, visible = false, card;
  const skeleton = {
    matches: selector => selector === '.pbfs > .pbfs-loading.pbfs-skel[aria-busy="true"]',
    parentElement: { querySelector(selector) {
      assert.equal(selector, ':scope > .pbfs-cfgsw-scrim > .pbfs-cfgsw .cs-grid .cs-card');
      return card;
    } },
  };
  const other = { matches: () => false };
  const page = { on() {}, waitForTimeout(delay) { ms += delay; },
    locator(selector) {
      assert.ok(selector.includes('.o_blockUI:visible') && selector.includes('[aria-busy="true"]:visible'));
      return { evaluateAll(check) {
        assert.ok(selector.includes('.pbfs-cfgsw .cs-loading:visible'));
        if (ms >= 100) card = { checkVisibility: () => visible };
        visible = ms >= 250;
        return check(ms >= 400 && ms < 550 ? [skeleton, other] : [skeleton]);
      }, count: () => 1 };
    },
  };
  const now = Date.now;
  try {
    Date.now = () => ms;
    const target = { waitFor() {}, boundingBox: () => ({ x: 12 }) };
    const office = new Office(page, meta);
    await office.settle(target);
    assert.ok(ms >= 800 && ms < 1000, 'wait for the other indicator and the full quiet period');
    office.pending.add({ resourceType: () => 'xhr', url: () => 'http://127.0.0.1:8169/board' });
    await assert.rejects(office.settle(target), /1 requests pending/);
    const otherGuide = new Office(page, loadCase('office.hand-over-access-while-away').meta);
    await assert.rejects(otherGuide.settle(target), /Screen did not settle/);
  } finally { Date.now = now; }
});

async function exercise({ meta, run }, lang, stale, pending = false) {
  const company = 'DEMO Sunrise Trading';
  const fields = { '.pbco-grid input.pbco-in:0': company };
  const role = { id: 1, name: 'Attendance', ability_ids: [1] };
  const doc = { id: 18, name: 'Sunrise · ' + (lang === 'vi' ? 'Thư chào mừng' : 'Welcome letter') };
  const layout = { id: 4, name: 'CSV', key: 'generic', shipped: true, file_type: 'csv' };
  const source = { id: 5, code: 'HV_SUNRISE_VN', state: 'active', company_id: [2, company], currency_id: [3, 'VND'] };
  const preview = { has_logo: true, company: { name: company + ' East', street: '12 Sunrise Lane', city: 'Hà Nội' } };
  const shift = lang === 'vi' ? 'Đóng gói Sunrise' : 'Sunrise packing';
  const draft = { version_id: 11, definition: { steps: [{ who: { role: 'payroll_mgr' } }, { key: 's2' }] } };
  const published = { version_id: 10 };
  const title = lang === 'vi' ? 'Mức đóng mẫu Sunrise' : 'Sunrise practice rates';
  const steps = [], chapters = [];
  let saved = false, checks = 0, elapsed = 0, last, sentence, uploaded = false;
  const idle = () => {};
  function field(s) {
    return { s, locator: child => field(s + ' ' + child), first: () => field(s + ':0'), last: () => field(s + ':last'),
      nth: i => field(s + ':' + i), filter: () => field(s), getByRole: (_, { name }) => field(String(name)),
      waitFor: idle, press: idle, scrollIntoViewIfNeeded: idle, blur: idle, click: idle, isChecked: () => true,
      fill(value) { fields[s] = value; }, inputValue: () => fields[s] ?? '17.5',
      evaluate: () => true, isVisible: () => true,
      selectOption(value) { fields[s] = value; },
      textContent: () => s.includes('pbva-plist') ? (lang === 'vi' ? 'Tất cả nhân viên công ty' : 'All company people')
        : lang === 'vi' ? 'Con người' : 'People',
      count: () => s.includes('ac-tabs') ? 7 : s.includes('pbam-warn') || s.includes('cs-flag.err') ||
        (stale && s.includes('passrole')) ? 0 : 1,
      setInputFiles(file) { assert.equal(file.mimeType, 'image/jpeg'); uploaded = true; },
      async innerText() {
        if (s.includes('pbva-personrow.is-on small')) return stale ? 'old' : 'vy.ho@sunrise.example';
        if (s.includes('pbva-pass-sub')) return 'vy.ho@sunrise.example';
        if (s.includes('pbva-')) return 'Vy Ho';
        if (s.includes('pbws-shift')) return shift;
        if (s.includes('pplw-result')) return stale ? 'old' : pending ? 'Ref 123' : title;
        if (s.includes('button.primary')) return lang === 'vi' ? 'Lưu' : 'Save';
        return '';
      } };
  }
  const office = {
    lang, context: { allowed_company_ids: [2] }, settle: idle,
    labels({ s }) {
      const ui = (en, vi) => ({ [lang]: lang === 'vi' ? vi : en });
      if (s.includes('ac-tabs')) return ui('People & assignments', 'Nhân viên và phân quyền');
      if (s.includes('pbva-modal-f')) return ui('Give selected roles', 'Giao các vai trò đã chọn');
      if (s === 'Give a role' || s === 'Giao vai trò') return ui('Give a role', 'Giao vai trò');
      if (s.includes('cs-title')) return ui('Payroll configurations', 'Cấu hình bảng lương');
      if (s.includes('cs-sort')) return ui('Operational schemas', 'Lược đồ hoạt động');
      if (s.includes('cs-chip.cyc')) return ui('Regular', 'Thường kỳ');
      if (s.includes('cs-chip.cur')) return ui('VND', 'VND');
      if (s.includes('cs-chip:0')) return ui('VN', 'VN');
      if (s.includes('cs-m-lbl')) return ui('components', 'thành phần');
      if (s.includes('Clone')) return ui('Clone', 'Sao chép');
      const label = s.includes('pbva-pass-sub') ? 'finance@sunrise.example' : s.includes('pbbl-detail-h h2') ? layout.name :
        s.includes('cs-card-nm') ? 'Copy' : s.endsWith('.nm') ? preview.company.name : s.endsWith('.ad') ? preview.company.street :
        lang === 'vi' ? 'Chọn' : 'Choose';
      return { [lang]: label };
    },
    call(model, method, args) {
      switch (method) {
        case 'get_problems': return { ok: true, counts: { error: pending && args[0] === 6 ? 1 : 0 } };
        case 'search_read': return model === 'pb.role.profile' ? [role, { ability_ids: [1, 2] }] : [source];
        case 'get_board': return model === 'pb.access' ? { delegations: [{ id: 2, reason: fields['.pbva-modal textarea'], mine: true, to: 'Vy Ho', state: 'active',
          date_start: isoDate(), date_end: isoDate(stale ? 7 : 6), profiles: [role.name], applied: 1 }] } : { layouts: [layout] };
        case 'user_options': return [{ id: 12, eligible: true, name: 'Linh Dao' }];
        case 'get_matrix': return { company_name: company, areas: [{ rows: [{ name: 'Pay', process_key: 'payrun', workflow_id: 9 }] }] };
        case 'get_workflow': return { published, draft: { draft_revision: 2,
          definition: { steps: [{ who: { mode: 'people', user_ids: [stale ? 13 : 12] } }, draft.definition.steps[1]] } } };
        case 'profile': return { ...preview, has_logo: uploaded && !stale };
        case 'load': return { shifts: [{ id: 7, name: shift, start: '07:00', end: '15:30',
          break_minutes: 30, paid_minutes: stale ? 450 : 480 }] };
        case 'read': if (model === 'pb.access.request') return [{
          state: stale ? 'rejected' : 'pending', kind: meta.key.includes('away') ? 'delegate' : 'grant',
          profile_ids: [role.id], target_user_id: [2, 'Vy Ho'], delegate_user_id: [2, 'Vy Ho'],
          reason: fields['.pbva-modal textarea'], date_start: isoDate(), date_end: isoDate(6),
        }];
          return [{ ...source, id: 6, code: 'COPY', state: stale ? 'active' : 'draft' }];
        case 'open': return { ...doc, subject: fields['.pbds-subject-in'], body: '${employee_name}' + (stale ? '' : sentence) };
        case 'get_layout': return { editable: true, name: 'Sunrise CSV', file_type: 'csv', delimiter: stale ? ',' : ';',
          copied_from: layout.name, column_rows: [{ header: 'Row' }] };
        default: assert.fail(method);
      }
    },
    async action(model, method, click, match) {
      await click();
      if (method === 'studio_data') {
        assert.ok(match(['people']));
        return { workspace: 'people', workspaces: [{ key: 'people', label: lang === 'vi' ? 'Con người' : 'People' }] };
      }
      if (method === 'get_workflow') { assert.ok(match([9])); return { draft, published }; }
      if (method === 'open') return doc;
      if (method === 'copy_layout') { assert.ok(match([4])); return { editable: true, id: 8, column_rows: [{}] }; }
      assert.ok(!saved);
      saved = true;
      const input = {
        grant_many: [[1], 2, fields['.pbva-modal textarea']],
        delegate: [{ kind: 'temporary', date_start: isoDate(), date_end: isoDate(6), profile_ids: [1] }],
        change_sign_in: [2, fields['#pbva-new-login'], true], save_draft: [11], save_shift: [{ name: shift }, false],
        bureau_clone: [source.id], save_layout: [8], save: model === 'pb.doc.studio' ? [doc.id] : [{ ...preview.company, logo: uploaded }],
        create_policy: [{ code: 'DEMO-SI-' + isoDate(30).replaceAll('-', ''), effective_date: isoDate(30),
          si_employee_rate: 8.5, si_employer_rate: 17.5 }],
      }[method];
      assert.ok(input && match(input), method);
      if (pending && model === 'pb.access') return { ok: true, pending, request_id: 12, access_request_id: 13,
        message: 'Sent for approval.' };
      if (method === 'create_policy') return { ok: true, name: title, applied: !pending, pending, reference: '123',
        request_id: pending ? 7 : 0, policy_id: pending ? 0 : 9 };
      return { ok: true, id: method === 'save_shift' ? 7 : 2, config_id: 6, name: 'Copy',
        draft_revision: 2, saved: true, profile: preview };
    },
  };
  office.page = { locator: field, evaluate: () => 'YQ==', keyboard: { insertText: v => { sentence = v; } } };
  await meta.prepare?.(office);
  await run({ meta, office, page: office.page,
    moveOfficePointer: () => ({ x: 12, y: 12 }), hold: idle,
    step(text, { chapter }) {
      if (!steps.length) assert.ok(chapter);
      if (chapter) chapters.push(screenWords(chapter, lang));
      const cue = screenWords(text, lang);
      for (const code of languages) assert.ok(cue[code].trim() && !cue[code].includes('@'));
      steps.push(cue);
      elapsed += cueDuration(false, steps.length, elapsed, minimumMs(cue, lang), meta.readingFloor);
    },
    tap({ s }) {
      assert.doesNotMatch(s, /set-password link|liên kết đặt mật khẩu|ac-handover/i);
      if (s.includes('pbva-personrow')) assert.equal(fields['.pbva-plist > select'], 'all');
      if (s.includes('pbva-pickable')) assert.equal(fields['.pbva-studio-scope select'], 'people');
      last = 'press';
    },
    highlight() { last = 'proof'; },
    async check(label, fn) { checks++; assert.equal(await fn(), true, label); },
  });
  assert.ok(saved);
  if (meta.key === 'office.update-company-details-and-logo') assert.equal(fields['.pbco-grid input.pbco-in:3'], preview.company.city);
  if (meta.key === 'office.give-someone-access') {
    assert.ok(office.preparedPeople && office.attendanceRole === role);
    const cached = meta.prepareNarration().map(line => screenWords(line, lang));
    for (const step of steps) assert.ok(cached.some(line => languages.every(k => line[k] === step[k])), step[lang]);
  }
  if (meta.key === 'office.set-up-a-pay-scheme') {
    const text = steps.map(step => step[lang]).join(' ');
    for (const word of lang === 'vi' ? ['Cấu hình bảng lương', 'Lược đồ hoạt động', 'Thường kỳ', 'thành phần', 'Sao chép']
      : ['Payroll configurations', 'Operational schemas', 'Regular', 'components', 'Clone']) assert.ok(text.includes(word), word);
    assert.doesNotMatch(text, /pay items|pay schemes|pay cycle/i);
  }
  assert.equal(last, 'proof');
  assert.equal(checks, 1);
  assert.ok(chapters.length >= 3 && chapters.length <= 6);
  assert.ok(elapsed >= 60000 && elapsed < 105000, String(elapsed));
  assert.ok(!brandWord.test(JSON.stringify([meta, steps, chapters, fields])));
}

for (const guide of guides) test(guide.meta.key + ' checks visible proof in both languages', async () => {
  for (const lang of screenLanguages(guide.meta)) {
    await exercise(guide, lang, false);
    await assert.rejects(exercise(guide, lang, true), assert.AssertionError);
    if (guide.meta.key === 'office.set-up-a-pay-scheme') {
      await assert.rejects(exercise(guide, lang, false, true), /result.counts.error/);
    }
    if (['office.update-an-insurance-rate', 'office.give-someone-access', 'office.hand-over-access-while-away'].includes(guide.meta.key)) {
      await exercise(guide, lang, false, true);
      await assert.rejects(exercise(guide, lang, true, true), assert.AssertionError);
    }
  }
});
