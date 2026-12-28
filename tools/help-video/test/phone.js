// Offline examples from the translated employee screens. No practice account needed.
const assert = require('node:assert/strict');
const { printedDay, printedMonth, leaveRow } = require('../cases/common');
const { loadCase } = require('../scenarios');
const { screenWords } = require('../captions');

const samples = {
  en: ['7 Jan 2027', 'Nov 2026', 'Oct 2026', '14 Jan 2027 ·1 day',
    '11 Jan 2027 to 13 Jan 2027 ·3 days', '12 Jan 2027 ·Half day, afternoon', 'Lan', 'Annual leave'],
  vi: ['7 thg 1 2027', 'thg 11 2026', 'thg 10 2026', '14 thg 1 2027 ·1 ngày',
    '11 thg 1 2027 đến 13 thg 1 2027 ·3 ngày', '12 thg 1 2027 ·Nửa ngày, buổi chiều', 'Lan Nguyen', 'Nghỉ phép năm'],
  id: ['7 Jan 2027', 'Nov 2026', 'Okt 2026', '14 Jan 2027 ·1 hari',
    '11 Jan 2027 sampai 13 Jan 2027 ·3 hari', '12 Jan 2027 ·Setengah hari, siang', 'Lan', 'Cuti tahunan'],
};

function dates(lang, [day, nov, oct, single, range, half]) {
  assert.equal(printedDay('2027-01-07', lang), day);
  assert.equal(printedMonth(new Date('2026-11-01'), lang), nov);
  assert.equal(printedMonth(new Date('2026-10-01'), lang), oct);
  // Inspect the history filter used by all five leave cases.
  const page = { locator: selector => ({
    filter({ has, hasText }) {
      assert.equal(selector, has ? '.pbew-lvlist [data-pbew-leave]' : '.pbew-lv-when');
      return has || hasText;
    },
  }) };
  for (const [line, start, end] of [[single, 14, 14], [range, 11, 13], [half, 12, 12]]) {
    const pattern = leaveRow(page, lang, '2027-01-' + start, '2027-01-' + end, line.split('·')[1]);
    assert.match(line, pattern);
    assert.match(line.replace(' ·', '\n· '), pattern);
    assert.doesNotMatch(line.replace('2027', '2026'), pattern);
    assert.doesNotMatch(line.replace('·', '·Half a day ·'), pattern);
    assert.doesNotMatch(line.replace('·', '·2 '), pattern);
    assert.doesNotMatch('2027-01-' + start, pattern);
    if (start !== end) assert.doesNotMatch(line.replace('13 ', '14 '), pattern);
  }
}

async function home(lang, name, annual) {
  const t = (en, vi, id) => ({ en, vi, id })[lang];
  const target = selector => ({ selector, locator: target, textContent: async () => annual, waitFor: async () => {} });
  const checks = [];
  const kit = {
    page: { locator: target },
    step: async title => screenWords(title, lang),
    endStep: async () => {}, scrollTo: async () => {}, highlight: async () => {},
    check: async (label, verify) => {
      assert.equal(await verify(), true, label);
      checks.push(label);
      return true;
    },
    text: async el => ({
      '.pbme-greet > em': name, '.pbme-need-body > b': '5',
      '.pbme-ring-in b': '9', '.pbme-leave-cap': '12',
    })[el.selector],
  };
  await loadCase('start.sign-in-and-home').run(kit, { lang, t });
  assert.equal(checks.length, 3);
}

async function test() {
  for (const [lang, sample] of Object.entries(samples)) {
    dates(lang, sample);
    await home(lang, sample[6], sample[7]);
  }
  await assert.rejects(home('vi', 'Nguyen', 'Nghỉ phép năm'), /Lan Nguyen/);
  await assert.rejects(home('en', 'Lan', 'Sick leave'), /annual leave/);
  console.log('PASS translated days, tax months, leave ranges, half days, greeting and annual leave');
}

test().catch(error => { console.error(error); process.exitCode = 1; });
