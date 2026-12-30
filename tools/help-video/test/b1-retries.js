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
    kit.office.call = async () => issued;
    await loan.run(kit, { t });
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

test('Only the loan opts into preparing speech before recording', () => {
  assert.deepEqual(caseKeys().filter(key => loadCase(key).meta.prepareNarration), ['office.give-a-loan']);
});
