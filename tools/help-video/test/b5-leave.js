// Run the actual scripts against in-memory replies, including a bad result
// for every film. No app, browser, speech, database or recording is needed.
const assert = require('node:assert/strict');
const { test } = require('node:test');
const { caseKeys, loadCase, screenLanguages } = require('../scenarios');
const { brandWord, languages } = require('../config');
const { screenWords, minimumMs } = require('../captions');
const { cueDuration } = require('../office-cue');
const { isoDate, nextWeekday, people } = require('../cases/common');
const rows = require('../../../pb_help_videos/data/catalog.json');
const cases = caseKeys().map(loadCase).filter(c => c.meta.set === 11);
assert.equal(cases.length, 10);

async function exercise({ meta, run }, lang, stale) {
  const annual = lang === 'vi' ? 'Nghỉ phép năm' : 'Annual leave';
  const employee = { id: 1, name: 'Lan Nguyen' }, kind = { id: 2, name: annual };
  const date = nextWeekday(4), month = isoDate().slice(0, 7);
  const pathSelect = '.pblk-row .pblk-path .pblk-pathsel:visible';
  const values = { '.pbhd-form select': 'public', [pathSelect]: '4' };
  const company = 'DEMO Sunrise Trading';
  const wholeDays = lang === 'vi' ? 'Cả ngày' : 'Whole days';
  const expectedKind = { name: annual, company, unit: wholeDays };
  const kinds = [expectedKind, { ...expectedKind, name: annual + ' (extra)' },
    { ...expectedKind, company: 'Every company' }, { ...expectedKind, unit: 'Half days' }];
  const search = '.emp-pick input';
  let focused, nameInView = false, activePerson = false;
  const route = { ready_key: 'both', id: 5, name: 'Two checks', steps: ['Manager', 'HR'] };
  const panel = { employee, cards: [kind], requests: [{ id: 3, type: kind, state: 'validate', range: '17' }] };
  const edition = () => ({ id: 10, name: values['input[name=name]'], full_time_only: true,
    country_id: 7, annual_days: Number(values['.pbgs-big input']) });
  let elapsed = 0, checks = 0, last, note, holiday;
  const steps = [], chapters = [];
  const idle = () => {};
  function field(s, matches = kinds) {
    return { selector: s, locator: child => field(s + ' ' + child, matches), nth: i => field(s + ':' + i),
      first: () => field(s + ':0'), last: () => field(s + ':last'),
      filter({ has, hasText }) {
        if (s === '.pblk-kind > small') return { company: hasText };
        if (s !== '.pblk-row') return field(s);
        return field(s, matches.filter(k => has?.company ? k.company.includes(has.company)
          : has?.selector === `.pblk-kind > b:text-is("${k.name}")` ||
            has?.selector === `td:nth-child(3):text-is("${k.unit}")`));
      },
      getAttribute: key => key === 'aria-checked' ? values[s] : '12',
      waitFor() {
        if (s.startsWith('.pblk-row')) assert.deepEqual(matches, [expectedKind]);
      },
      scrollIntoViewIfNeeded() {
        if (s.startsWith('.pblk-row ')) nameInView = s === '.pblk-row td:first-child';
      },
      evaluate: idle,
      click: () => { focused = s; }, blur: () => { focused = null; },
      press(key) {
        assert.deepEqual([s, focused, activePerson, key], [search + ':focus', search, true, 'Enter']);
        values[search] = employee.name;
      },
      check: () => { values[s] = true; }, isChecked: () => values[s],
      isVisible: () => true, fill(value) {
        values[s] = value;
        if (s === '.ap-form input[type=date]:0') values['.ap-form input[type=date]:last'] = value;
      },
      inputValue: () => s.includes('pblk-link') ? '5' : values[s] ?? '',
      selectOption: value => { values[s] = value.label ?? value; },
      textContent: () => values[s.replace(' option:checked', '')],
      innerText() {
        if (s.includes('option:checked')) return 'Two checks (Manager → HR)';
        if (s.includes('.yr b') || s.includes('pbhd-year')) return month.slice(0, 4);
        if (s.includes('.sent')) return '17';
        if (s.includes('.pos')) return '+1';
        if (s.includes('td:3')) return '7';
        assert.fail(s);
      },
    };
  }
  const office = {
    lang, labels: () => ({ en: 'Save', vi: 'Lưu' }), settle: idle,
    async action(model, method, press, matches) {
      await press();
      const result = (args, reply) => {
        if (matches) assert.ok(matches(args, {}), method);
        return reply;
      };
      switch (method) {
        case 'apply_on_behalf': return result([1, 2, date, date], { ok: true, state: 'confirm', id: 3 });
        case 'get_calendar_people': return { month, only_off: true, rows: [{ employee,
          cells: { [month + '-17']: { leave: { id: stale ? 4 : 3, state: 'approved' } } } }] };
        case 'get_person_panel': return panel;
        case 'get_change_form': return { employee, kind, left: 7 };
        case 'change_balance': return result([1, 2, 'add', 1, values['.pbto-change input[type=text]']],
          { ok: true, id: 4, left: 8 });
        case 'decide':
          note = values['.pbam-modalbox textarea'];
          return result([12, 'hr', 'reject', note], { state: 'rejected' });
        case 'add':
          holiday = { name: values['.pbhd-form input[type=text]'], date: values['.pbhd-form input[type=date]:0'],
            kind: 'public', days: 1 };
          return result([1, holiday.name, holiday.date], {});
        case 'save_kind': return { id: 8, state: 'off' };
        case 'set_kind_path': return result([2, 5], { kind_id: 2, main_path_id: 5 });
        case 'blank': return { countries: [{ code: 'VN', id: 7 }] };
        case 'save': return { edition: edition(), status: 'draft' };
        case 'download_records': return { ok: true, rows: 2, entries: 3, filename: 'leave-records-test.xlsx',
          file_b64: Buffer.from(stale ? 'PKwrong' : 'PKfile').toString('base64') };
        default: assert.fail(model + '.' + method);
      }
    },
    call(model, method) {
      switch (method) {
        case 'read':
          if (model === 'biz.approval.request') return [{ res_id: 3, res_model: 'hr.leave', state: 'pending' }];
          return [{ employee_id: [1, employee.name], request_date_from: date, request_date_to: date,
            number_of_days: stale ? 2 : 1, state: meta.key.includes('refuse') ? 'refuse' : 'confirm' }];
        case 'get_request': return { state: 'rejected', decisions: [{ action: 'reject', reason: stale ? '' : note }] };
        case 'get_person_panel': return { type_id: 2, record: { rows: [{ effect: true, days: -1, run: stale ? 8 : 7 }] } };
        case 'get_change_form': return { left: stale ? 7 : 8 };
        case 'get_holiday_calendar': return { view: { holidays: stale ? [] : [holiday] } };
        case 'get_board': return { paths: [route, { ready_key: 'manager', id: 4 }],
          options: { units: [{ key: 'day', label: wholeDays }] } };
        case 'get_kind': return { name: annual, company, path_id: stale ? 4 : 5, country: 'VN', unit: 'day', state: stale ? 'on' : 'off',
          names: Object.fromEntries(languages.map((l, i) => [l, values['.pblk-drawer input[maxlength="80"]:' + i]])) };
        case 'load': return { edition: edition(), status: stale ? 'live' : 'draft' };
        default: assert.fail(method);
      }
    },
  };
  async function download(event) {
    assert.equal(event, 'download');
    const fs = require('node:fs/promises');
    const path = require('node:path');
    const folder = await fs.mkdtemp(path.join(require('node:os').tmpdir(), 'b5-xlsx-'));
    const file = path.join(folder, 'leave-records-test.xlsx');
    await fs.writeFile(file, 'PKfile');
    return { failure: () => null, suggestedFilename: () => path.basename(file),
      path: () => file, delete: () => fs.rm(folder, { recursive: true }) };
  }
  await run({ meta, office, page: { locator: field, waitForEvent: download }, moveOfficePointer: () => ({ x: 24, y: 12 }),
    step(text, { chapter }) {
      if (!steps.length) assert.ok(chapter);
      if (chapter) chapters.push(screenWords(chapter, lang));
      const cue = screenWords(text, lang);
      for (const l of languages) assert.ok(cue[l].trim() && !cue[l].includes('@'));
      steps.push(cue);
      elapsed += cueDuration(false, steps.length, elapsed, minimumMs(cue, lang), meta.readingFloor);
    },
    tap({ selector }, opts) {
      last = 'press';
      if (selector.startsWith('.kc button')) {
        assert.equal(selector, `.kc button:has(.kn:text-is("${annual}"))`);
        assert.equal(opts.keyboard, false);
        assert.equal(opts.pointAt.selector, selector + ' .dot');
        values[selector] = 'true';
      }
      if (selector.includes('.pbto-apply .m-f')) assert.equal(opts.keyboard, false);
      if (selector.startsWith('.pblk-row')) {
        assert.equal(selector, '.pblk-row td:first-child');
        assert.ok(nameInView, 'Scroll the name back into view after changing the path');
      }
    },
    highlight({ selector }, opts) {
      last = 'proof';
      if (selector.startsWith('.emp-opt')) {
        assert.equal(selector, '.emp-opt[aria-selected="true"]:has(.nm:text-is("Lan Nguyen"))');
        assert.ok(opts.park);
        activePerson = true;
      }
    },
    async check(label, fn) { checks++; assert.equal(await fn(), true, label); },
  });
  assert.equal(last, 'proof');
  assert.equal(checks, 1);
  assert.equal(brandWord.test(JSON.stringify([meta, steps, chapters, values])), false);
  assert.ok(chapters.length >= 3 && chapters.length <= 6, chapters.length);
  assert.ok(elapsed >= 60000 && elapsed < 105000, 'Planned reading time ' + elapsed);
}

for (const guide of cases) test(guide.meta.key + ' checks the saved result in both screen languages', async () => {
  const { meta } = guide;
  const row = rows.find(r => r.key === meta.key);
  assert.deepEqual([meta.shape, meta.role, meta.group, meta.variant, meta.login],
    ['wide', 'office', 'Back office', 'main', people.hr.login]);
  assert.deepEqual(screenLanguages(meta), ['en', 'vi']);
  assert.equal(meta.workforceLens, row.screen.lens);
  for (const lang of languages) {
    assert.equal(row.langs[lang].title, meta.title[lang]);
    assert.deepEqual(row.langs[lang].phrases, meta.ask[lang]);
  }
  for (const lang of screenLanguages(meta)) {
    await exercise(guide, lang, false);
    await assert.rejects(exercise(guide, lang, true), assert.AssertionError);
  }
});
