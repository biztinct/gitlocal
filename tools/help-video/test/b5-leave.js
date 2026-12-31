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
  const values = { '.pbhd-form select': 'public', '.pblk-row .pblk-pathsel:visible': '4' };
  const route = { ready_key: 'both', id: 5, name: 'Two checks', steps: ['Manager', 'HR'] };
  const panel = { employee, cards: [kind], requests: [{ id: 3, type: kind, state: 'validate', range: '17' }] };
  const edition = () => ({ id: 10, name: values['input[name=name]'], full_time_only: true,
    country_id: 7, annual_days: Number(values['.pbgs-big input']) });
  let elapsed = 0, checks = 0, last, note, holiday;
  const steps = [], chapters = [];
  const idle = () => {};
  function field(s) {
    return { locator: child => field(s + ' ' + child), nth: i => field(s + ':' + i),
      first: () => field(s + ':0'), last: () => field(s + ':last'), filter: () => field(s),
      getAttribute: () => '12', waitFor: idle, scrollIntoViewIfNeeded: idle, evaluate: idle,
      blur: idle, click: idle, check: () => { values[s] = true; }, isChecked: () => values[s],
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
        case 'get_board': return { paths: [route, { ready_key: 'manager', id: 4 }] };
        case 'get_kind': return { path_id: stale ? 4 : 5, country: 'VN', unit: 'day', state: stale ? 'on' : 'off',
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
    tap() { last = 'press'; }, highlight() { last = 'proof'; },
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
