// Offline only. Run the case scripts against delayed fields and a moving board.
const assert = require('node:assert/strict');
const { test } = require('node:test');
const vm = require('node:vm');
const { isoDate } = require('../cases/common');
const { loadCase, caseKeys } = require('../scenarios');
const { minimumMs, screenWords } = require('../captions');
const { cueDuration } = require('../office-cue');

function fixture(lang) {
  const t = (en, vi) => lang === 'vi' ? vi : en;
  const locator = selector => ({
    selector, locator, first() { return this; }, last() { return this; }, filter() { return this; },
    nth(i) { return locator(selector + ':' + i); }, waitFor() {}, getAttribute() { return '7'; },
    fill(value) { this.value = value; }, inputValue() { return this.value ?? nextMonth; },
    getByRole(role, { name }) { return locator(name); },
    evaluate(fn) { return fn(this); },
    scrollIntoView(opts) { assert.equal(this.settled, true); assert.equal(opts.block, 'center'); this.centered = true; },
  });
  const titles = [], chapters = [];
  const kit = {
    lang, page: { locator, getByRole: locator },
    office: { lang, labels: async el => ({ [lang]: el.selector }), settle: async el => { el.settled = true; } },
    step(title, { chapter } = {}) {
      titles.push(screenWords(title, lang));
      if (chapter) chapters.push(chapter);
    },
    choose() {}, tap() {}, highlight() {}, check: async (_, check) => assert.ok(await check()),
  };
  return { kit, t, titles, chapters };
}

const month = isoDate().slice(0, 7);
const end = new Date(month + '-01T00:00:00Z');
end.setUTCMonth(end.getUTCMonth() + 1, 0);
const period = [month + '-01', end.toISOString().slice(0, 10)];
end.setUTCDate(end.getUTCDate() + 1);
const nextMonth = end.toISOString().slice(0, 7);

for (const lang of ['en', 'vi']) {
  test('Inputs waits for both new dates and checks the upload in ' + lang, async () => {
    const { kit, t } = fixture(lang);
    const label = t('This month', 'Tháng này');
    const current = { id: 'current', label, date_from: period[0], date_to: period[1] };
    const names = ['Lan Nguyen', 'Mai Le', 'Minh Tran'];
    let selected = false, rendered = false, saved = false;
    kit.tap = el => { if (el.selector === label) selected = true; };
    kit.page.waitForFunction = (fn, expected) => {
      assert.ok(selected);
      const read = values => vm.runInNewContext('(' + fn + ')(expected)', {
        expected, document: { querySelectorAll: () => values.map(value => ({ value })) },
      });
      for (const values of [[], ['', ''], [period[0], ''], [period[0], period[0]]]) assert.equal(read(values), false);
      assert.equal(read(period), true);
      rendered = true;
    };
    kit.page.waitForEvent = () => ({ setFiles() { assert.ok(rendered); } });
    const pending = { pending: true, request_id: 3, with_whom: 'Bao Do', total_lines: 3 };
    kit.office.action = async (_, method, perform, match) => {
      await perform();
      if (method === 'get_defaults') return {
        company: 'DEMO Sunrise Trading', sources: [{ id: 'excel' }], periods: [{ id: 'custom' }, current],
        configs: [{ id: 2, name: t('Sunrise monthly pay and bonuses', 'Lương tháng và thưởng Sunrise') }],
      };
      if (method === 'create_and_load') {
        assert.ok(match([{ ...current, formula_config_id: '2' }]));
        assert.ok(!match([{ ...current, formula_config_id: '2', date_to: '' }]));
        return { batch_id: 4, total_lines: 3, matched: 3, new: 0, errors: 0, error: null, lines: names.map(name => ({ name })) };
      }
      assert.ok(match([4]));
      if (method === 'do_validate') return { lines: names.map(() => ({ state: 'validated' })) };
      assert.equal(method, 'do_process');
      return pending;
    };
    kit.office.call = async () => { saved = true; return pending; };
    await loadCase('office.load-pay-data').run(kit, { t });
    assert.ok(saved);
  });

  test('Approval centers Bao after layout and before the outline in ' + lang, async () => {
    const { kit, titles } = fixture(lang);
    const stop = new Error('stop before switching accounts');
    kit.office.call = async (_, method, args, { lane }) => ({ lanes: { [lane]: { rows: [
      { id: 7, balance_ok: true, net: 50155500, employees: 3, approval: { with: 'Bao Do' } },
    ] } } });
    kit.office.action = async (_, method, perform) => perform();
    kit.highlight = (target, opts) => {
      if (titles.length !== 4) return;
      assert.match(target.selector, /data-card="7".*pk-route.*who/);
      assert.ok(target.centered && opts.text && opts.preoutline);
      throw stop;
    };
    await assert.rejects(loadCase('office.send-run-for-approval').run(kit), e => e === stop);
  });

  test('Loan uses its prepared lines and fits slow transitions in ' + lang, async () => {
    const { kit, t, titles, chapters } = fixture(lang);
    const loan = loadCase('office.give-a-loan');
    const rows = [1, 2, 3].map(month => ({ month, amount: 1000000 }));
    const issued = { id: 1, state: 'running', kind: 'loan', employee_id: 9, schedule: rows,
      reason: t('Travel to work', 'Chi phí đi làm'), balance_label: '3m', amount_label: '3m' };
    const pairs = [];
    kit.highlight = (el, opts) => { if (opts?.also) pairs.push([el.selector, opts.also[0].selector]); };
    kit.text = () => 'Lan Nguyen';
    kit.office.labels = async el => ({ [lang]: el.selector.includes('head') ?
      t('New loan', 'Khoản vay mới') : t('Send for approval', 'Gửi duyệt') });
    kit.office.action = async (_, method, perform, match) => {
      await perform();
      if (method === 'employee_options') {
        assert.ok(match(['Lan']));
        return [{ id: 9, name: 'Lan Nguyen', currency: 'VND' }];
      }
      if (method === 'plan_preview') {
        assert.ok(match([{ plan_amount: 1000000 }]));
        return { ok: true, each: 1000000, months: 3, last: 1000000, rows };
      }
      assert.equal(method, 'create_loan');
      assert.ok(match([{ employee_id: 9, amount: 3000000 }]));
      return issued;
    };
    const frames = [];
    kit.office.settle = async el => {
      el.closest = () => ({
        scrollHeight: 850, scrollTo: ({ top }) => frames.push(top),
        getBoundingClientRect: () => ({ top: 20, bottom: 700 }),
      });
      el.classList = { contains: name => el.selector === '.' + name };
      el.getBoundingClientRect = () => ({ top: 30, bottom: 690 });
      el.evaluate = fn => vm.runInNewContext('(' + fn + ')(el)', { el, innerHeight: 720 });
    };
    const fixtureLocator = kit.page.locator;
    kit.page.locator = selector => ({ ...fixtureLocator(selector), count: async () => 0 });
    kit.office.call = async (_, method) => method === 'get_board'
      ? { setup: { missing: 0, schemes: [{ rule_id: 2 }] } } : issued;
    await loan.run(kit, { t });
    assert.deepEqual(frames, [0, 850, 850]);
    assert.equal(chapters.length, 3);
    assert.equal(titles.length, 10);
    assert.deepEqual(pairs, [['input[type=number]', 'input[type=month]'], ['textarea', '.on']]);
    assert.deepEqual(loan.meta.prepareNarration().map(line => screenWords(line, lang)),
      titles.filter((_, i) => i !== 0 && i !== 8));
    for (const gap of [0, 6500]) {
      let ms = 0;
      for (const [i, title] of titles.entries()) {
        ms += gap;
        const floor = minimumMs(title, lang, 4500);
        ms += cueDuration(false, i + 1, ms, floor, loan.meta.readingFloor);
      }
      assert.ok(ms >= 60000 && ms <= 120000, 'Simulated duration ' + ms);
    }
  });
}

test('The loan and role guides prepare speech before recording', () => {
  assert.deepEqual(caseKeys().filter(key => loadCase(key).meta.set !== 13 && loadCase(key).meta.prepareNarration), ['office.give-a-loan', 'office.give-someone-access']);
});

for (const lang of ['en', 'vi']) test('Bank download keeps short captions and ends on the saved file in ' + lang, async () => {
  const { kit, titles } = fixture(lang);
  const file = { filename: 'practice.txt', downloadable: true, request_id: 8, released: false,
    byte_size: 4, row_count: 3, control_total: 50155500, excluded_count: 0 };
  const fs = require('node:fs/promises');
  const folder = await fs.mkdtemp(require('node:path').join(require('node:os').tmpdir(), 'bank-case-'));
  const output = require('node:path').join(folder, file.filename);
  try {
    await fs.writeFile(output, 'test');
    let prepared = false, saved = false, refreshed = false;
    kit.page.waitForEvent = async event => {
      assert.equal(event, 'download');
      return { failure: () => null, path: () => output, suggestedFilename: () => file.filename,
        delete: async () => { await fs.unlink(output); saved = true; } };
    };
    kit.text = el => el.selector.includes('lane-h') ? 'Tiền chi ra' : file.filename;
    kit.office.labels = async () => ({
      en: prepared ? 'Download approved file' : 'Prepare and approve now (no approval needed)',
      vi: prepared ? 'Tải tệp đã duyệt' : 'Tạo và duyệt ngay (không cần phê duyệt)',
    });
    kit.office.action = async (_, method, click) => {
      await click();
      if (method === 'prepare_bank_file') { prepared = true; return file; }
      if (method === 'download_bank_file') return { type: 'ir.actions.act_url' };
      assert.equal(method, 'get_delivery_data');
      if (saved) { refreshed = true; return { bank_file: file }; }
      return { run: { id: 1, approved: true, headcount: 3 }, bank_file: { fast_lane: true },
        validation: { eligible: 3, excluded_count: 0 } };
    };
    kit.office.call = async () => ({ bank_file: file });
    let last;
    kit.highlight = el => {
      last = el.selector;
      if (last.includes('.meta .nm')) assert.ok(saved && refreshed && el.settled);
    };
    await loadCase('office.download-the-bank-file').run(kit);
    assert.equal(last, '.pbpd-file .meta .nm');
    assert.match(titles.at(-1).vi, /chưa được chuyển/);
    assert.ok(titles.every(line => Object.values(line).every(text => text.length < 90)));
  } finally {
    await fs.rm(folder, { recursive: true, force: true });
  }
});

test('Awards rejects a missing bonus item on the very first preview', async () => {
  const { kit, t } = fixture('en');
  kit.office.labels = async () => ({ en: 'Choose' });
  const locate = kit.page.locator;
  kit.page.locator = selector => ({ ...locate(selector), locator: child =>
    child === 'select' ? { inputValue: () => 'bonus' } : locate(child) });
  kit.office.action = async (_, method, click) => {
    await click();
    if (method === 'employee_options') return [{ id: 5, name: 'Lan Nguyen' }];
    if (method === 'preview_queue') return { ok: false, code_ok: false };
    return 1;
  };
  await assert.rejects(loadCase('office.pay-a-bonus').run(kit, { t }), /opened.code_ok/);
});
