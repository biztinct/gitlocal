const assert = require('node:assert/strict');
const { people, tabs } = require('./common');

const meta = {
  key: 'leave.see-days-left', group: 'Leave', set: 1, role: 'employee',
  title: { en: 'See how many days you have left', vi: 'Xem bạn còn bao nhiêu ngày nghỉ', id: 'Lihat sisa hari cuti' },
  ask: {
    en: ['how many days can I take', 'leave balance'],
    vi: ['còn bao nhiêu ngày nghỉ', 'xem số dư phép'],
    id: ['sisa hari cuti', 'cek saldo cuti'],
  },
  pages: ['/my/work/leave'], login: people.employee.login,
};

function numbers(text) {
  const values = text.replaceAll('−', '-').match(/-?\d+(?:[.,]\d+)?/g) || [];
  return values.map(value => Number(value.replace(',', '.')));
}

async function run(kit, { t }) {
  const page = kit.page;
  // pb_me_portal_website/views/pbme_chrome.xml:59–62; tab URL in pb_me_portal/models/pb_me_home.py:266.
  const leave = tabs(page).leave;
  // seed/seed.py:72–74 supplies these names. The card headings render in capitals.
  const annualName = t(/^Annual leave$/iu, /^Nghỉ phép năm$/iu, /^Cuti tahunan$/iu);
  const sickName = t(/^Sick leave$/iu, /^Nghỉ ốm$/iu, /^Cuti sakit$/iu);
  // pb_ess_workforce/views/portal_templates.xml:390–399.
  const tiles = page.locator('.pbme-tiles');
  const cards = tiles.locator('.pbme-tile');
  const heading = page.locator('.pbme-tile-l');
  const annual = cards.filter({ has: heading.filter({ hasText: annualName }) });
  const sick = cards.filter({ has: heading.filter({ hasText: sickName }) });
  const annualLeft = annual.locator('.pbme-tile-v');
  const sickLeft = sick.locator('.pbme-tile-v');
  const sickWaiting = sick.locator('.pbew-tile-wait > span');
  const annualUsed = annual.locator('.pbme-tile-y');

  await kit.step({
    en: 'Tap {ui:Leave} at the bottom.',
    vi: 'Chạm {ui:Nghỉ phép} ở cuối màn hình.',
    id: 'Ketuk {ui:Cuti} di bagian bawah.',
  });
  await kit.scrollTo(leave);
  await kit.tap(leave);

  await kit.step({
    en: 'Each kind of leave has its own box.',
    vi: 'Mỗi loại ngày nghỉ có một ô riêng.',
    id: 'Setiap jenis cuti punya kotak sendiri.',
  });
  await kit.scrollTo(tiles);

  await kit.step({
    en: 'The big number shows how many days you have left.',
    vi: 'Số lớn cho biết bạn còn bao nhiêu ngày.',
    id: 'Angka besar menunjukkan sisa hari cuti.',
  });
  if (!await kit.check('Annual and sick leave show nine and thirty days left', async () => {
    assert.equal(await annual.count(), 1, 'Expected one annual leave card');
    assert.equal(await sick.count(), 1, 'Expected one sick leave card');
    assert.deepEqual(numbers(await kit.text(annualLeft)), [9], 'Annual days left');
    assert.deepEqual(numbers(await kit.text(sickLeft)), [30], 'Sick days left');
    assert.deepEqual(numbers(await kit.text(sickWaiting)), [1], 'Sick days waiting for approval');
    return true;
  })) return;

  await kit.step({
    en: 'The line below shows how many days you have used.',
    vi: 'Dòng bên dưới cho biết bạn đã dùng bao nhiêu ngày.',
    id: 'Baris di bawah menunjukkan berapa hari yang sudah dipakai.',
  });
  await kit.check('Annual leave shows three of twelve days used', async () => {
    await kit.scrollTo(annualUsed);
    assert.deepEqual(numbers(await kit.text(annualUsed)), [3, 12], 'Annual days used and granted');
    return true;
  });
}

module.exports = { meta, run };
