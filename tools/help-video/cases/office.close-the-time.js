const assert = require('node:assert/strict');
const { people, nextWeekday } = require('./common');
const { words } = require('../office');

const meta = {
  key: 'office.close-the-time', group: 'Back office', set: 5, role: 'office', shape: 'wide',
  login: people.hr.login, pages: ['/bizapp/action-pb_workforce', 'Workforce > Close'],
  workforceLens: 'close',
  ready: '[data-coach="wf-close"] .pbmc-title',
  title: words('Check and close a week of time', 'Kiểm tra và chốt công một tuần', 'Periksa dan tutup jam kerja mingguan'),
  ask: words(['weekly close', 'check hours', 'lock a week', 'send time to payroll'],
    ['chốt công tuần', 'kiểm tra giờ làm', 'khóa tuần', 'gửi giờ làm để tính lương'],
    ['tutup minggu', 'periksa jam kerja', 'kunci minggu', 'kirim jam kerja ke penggajian']),
};

async function run(kit, { t }) {
  const { page, office } = kit;
  const say = (en, vi, id, chapter) => kit.step(words(en, vi, id), { chapter });
  const dates = Array.from({ length: 7 }, (_, i) => nextWeekday(i + 1, -1));
  const head = page.locator('[data-coach="wf-close"]');
  const rail = page.locator('[data-coach="wf-close-handoff"]');
  const checks = rail.locator('.pbmc-chk');
  const totals = rail.locator('.pbmc-tot');

  const activeTab = page.locator('[data-coach="wf-tabs"] button[aria-current="page"]');
  const tab = await office.labels(activeTab.locator('.pbms-rail__l'), words('Close', 'Chốt kỳ', 'Tutup'));
  await say(`{ui:${tab.en}} opens on this week. Go back to last week to check a full week.`,
    `{ui:${tab.vi}} mở ở tuần này. Quay lại tuần trước để kiểm tra một tuần trọn vẹn.`,
    `{ui:${tab.id}} menampilkan minggu ini. Kembali ke minggu lalu untuk memeriksa satu minggu penuh.`,
    words('Choose the week', 'Chọn tuần', 'Pilih minggu'));
  await kit.highlight(activeTab, { also: [page.locator('.wfctx-weeklabel')] });

  const back = page.locator('.wfctx-week button.wfctx-nav:has(.wfctx-flip)');
  await say('Click the left arrow to go back one week.',
    'Bấm mũi tên bên trái để quay lại một tuần.',
    'Klik panah kiri untuk mundur satu minggu.');
  const week = await office.action('pb.close', 'get_close_data', () => kit.tap(back));
  assert.deepEqual(week.days.map(day => day.iso), dates);
  assert.ok(week.days.every(day => !day.locked && !day.is_future));
  assert.ok(!week.department_id && week.can_manage_locks);

  // The picker updates before the response replaces the old week's body.
  const number = head.locator('.pbmc-title').filter({ hasText: new RegExp('\\b' + week.week_no + '$') });
  await office.settle(number);
  const chips = head.locator('.pbmc-chip.is-open');
  assert.deepEqual(await chips.evaluateAll(els => els.map(el => el.title.split(' · ')[0])),
    week.days.map(day => day.sublabel));
  await say('Check the number beside {ui:Close week}. You will lock all seven days.',
    'Kiểm tra số tuần ở dòng {ui:Đóng tuần}. Đây là bảy ngày bạn sẽ khóa.',
    'Periksa nomor di samping {ui:Close week}. Tujuh hari ini akan dikunci bersama.');
  await kit.highlight(number, { also: [head.locator('.pbmc-chips')] });

  await say('Missing clock times? Fix those first. This week has nothing left to fix.',
    'Nếu thiếu giờ chấm công, hãy sửa trước. Tuần này không còn gì cần sửa.',
    'Ada jam absen yang kurang? Perbaiki dulu. Minggu ini semuanya sudah beres.',
    words('Check the hours', 'Kiểm tra giờ làm', 'Periksa jam kerja'));
  assert.ok(week.can_lock && week.stats.clean === 15 && week.flagged_total === 0);
  await kit.highlight(page.locator('[data-coach="wf-close-flags"] .pbmc-empty > b'), {
    also: [head.locator('.pbmc-pill--green')],
  });

  const handoff = await office.labels(rail.locator('h6'), words('Payroll handoff', 'Chuyển giao tiền lương', 'Payroll handoff'));
  const hours = (index, labels) => office.labels(totals.nth(index).locator(':scope > span'), labels);
  const regular = await hours(0, words('Regular hours', 'Giờ thông thường', 'Regular hours'));
  await say(`Under {ui:${handoff.en}}, {ui:${regular.en}} shows 120 hours this week.`,
    `Trong {ui:${handoff.vi}}, mục {ui:${regular.vi}} hiển thị 120 giờ trong tuần này.`,
    `Di {ui:${handoff.id}}, {ui:${regular.id}} menunjukkan 120 jam minggu ini.`,
    words('Review the payroll totals', 'Xem tổng giờ tính lương', 'Tinjau total jam untuk gaji'));
  assert.equal(week.handoff.regular, 120);
  assert.match(await kit.text(totals.nth(0).locator('b')), /^120[.,]0$/);
  await kit.highlight(totals.nth(0));

  const overtime = await hours(1, words('Overtime', 'Tăng ca', 'Lembur'));
  const bonus = await hours(2, words('Bonus hours', 'Giờ thưởng', 'Jam bonus'));
  await say(`Check {ui:${overtime.en}} and {ui:${bonus.en}} separately. Both are zero this week.`,
    `Kiểm tra riêng {ui:${overtime.vi}} và {ui:${bonus.vi}}. Tuần này cả hai đều bằng không.`,
    `Periksa {ui:${overtime.id}} dan {ui:${bonus.id}} secara terpisah. Keduanya nol minggu ini.`);
  assert.equal(week.handoff.overtime, 0);
  assert.equal(week.handoff.bonus, 0);
  await kit.highlight(totals.nth(1), { also: [totals.nth(2)] });

  await say('Check the {ui:Overtime} row and the clock corrections. All need a decision.',
    'Kiểm tra các yêu cầu {ui:Làm thêm giờ} và sửa giờ chấm công đã được xử lý.',
    'Pastikan semua permintaan {ui:Overtime} dan koreksi absen sudah diputuskan.');
  assert.deepEqual(week.checklist.filter(item => !item.done).map(item => item.key), ['locks']);
  const locks = week.checklist.findIndex(item => item.key === 'locks');
  await kit.highlight(checks.nth(0), { also: [checks.nth(1)] });

  await say('Check how many days are still unlocked. Check the dates one last time.',
    'Xem còn bao nhiêu ngày chưa khóa. Kiểm tra ngày một lần nữa.',
    'Lihat berapa hari yang belum dikunci. Periksa lagi tanggalnya.',
    words('Lock the week', 'Khóa tuần', 'Kunci minggu'));
  await kit.highlight(checks.nth(locks), { also: [page.locator('.wfctx-weeklabel')] });

  // Read the action span without the icon or the nested help button.
  const lock = rail.locator('button[data-coach="wf-close-lock"]');
  const lockText = await office.labels(lock.locator(':scope > span:nth-child(2)'),
    words('Lock week & send to payroll', 'Khóa tuần và gửi vào bảng lương', 'Lock week & send to payroll'));
  await say(`When everything is correct, click {ui:${lockText.en}}.`,
    `Khi mọi thứ đã đúng, bấm {ui:${lockText.vi}}.`,
    `Jika semuanya benar, klik {ui:${lockText.id}}.`);
  assert.ok(await lock.isEnabled(), 'Week cannot be locked. Check the outstanding items.');
  const result = await office.action('pb.close', 'lock_days', () => kit.tap(lock));
  assert.deepEqual(result.locked, dates);
  const locked = rail.locator('[data-coach="wf-close-locked"]');
  await locked.waitFor();

  await say('Look for {ui:Week locked}. You can still read these times, but you cannot edit them.',
    'Tìm dòng {ui:Tuần bị khóa}. Bạn vẫn xem được giờ làm nhưng không thể sửa.',
    'Cari {ui:Week locked}. Jam kerja tetap bisa dilihat, tetapi tidak bisa diubah.');
  await kit.highlight(locked);
  await kit.check('All seven dates are locked on screen and after reading the week again', async () => {
    const saved = await office.call('pb.close', 'get_close_data', [], { week_start: dates[0] });
    assert.deepEqual(saved.days.map(day => day.iso), dates);
    assert.equal(await kit.text(locked.locator('b')), t('Week locked', 'Tuần bị khóa', 'Week locked'));
    return saved.all_locked && saved.days.every(day => day.locked) &&
      await head.locator('.pbmc-chip.is-locked').count() === 7 && await checks.count() === saved.checklist.length &&
      await rail.locator('.pbmc-chk.is-done').count() === saved.checklist.length;
  });
}

module.exports = { meta, run };
