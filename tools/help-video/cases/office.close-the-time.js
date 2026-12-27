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

  const tab = await office.labels(page.locator('[data-coach="wf-tabs"] button[aria-current="page"] .pbms-rail__l'),
    words('Close', 'Chốt kỳ', 'Tutup'));
  await say(`${tab.en} opens on this week. Go back to last week to check a full week.`,
    `${tab.vi} mở ở tuần này. Quay lại tuần trước để kiểm tra một tuần trọn vẹn.`,
    `${tab.id} menampilkan minggu ini. Kembali ke minggu lalu untuk memeriksa satu minggu penuh.`,
    words('Choose the week', 'Chọn tuần', 'Pilih minggu'));
  await kit.highlight(page.locator('.wfctx-weeklabel'));

  const back = page.locator('.wfctx-week button.wfctx-nav:has(.wfctx-flip)');
  const previous = await office.labels(back, words('Previous week', 'Tuần trước', 'Previous week'), 'title');
  await say(`To check the last full week, click the ${previous.en} arrow.`,
    `Để kiểm tra tuần vừa qua, bấm mũi tên ${previous.vi}.`,
    `Untuk memeriksa minggu lalu, klik panah ${previous.id}.`);
  const week = await office.action('pb.close', 'get_close_data', () => kit.tap(back));
  assert.deepEqual(week.days.map(day => day.iso), dates);
  assert.ok(week.days.every(day => !day.locked && !day.is_future));
  assert.ok(!week.department_id && week.can_manage_locks);

  await say('Check the week number. The seven days shown here are the days you will lock.',
    'Kiểm tra số tuần. Bảy ngày ở đây là những ngày bạn sẽ khóa.',
    'Periksa nomor minggu. Tujuh hari ini akan dikunci bersama.');
  await kit.highlight(head.locator('.pbmc-chips'));
  assert.equal(await head.locator('.pbmc-chip.is-open').count(), 7);

  await say('Look for missing clock times or hours that need checking. Resolve those first.',
    'Tìm lần chấm công bị thiếu hoặc giờ làm cần kiểm tra. Hãy xử lý trước khi chốt.',
    'Cari catatan absen yang hilang atau jam yang perlu diperiksa. Selesaikan dulu.',
    words('Check the hours', 'Kiểm tra giờ làm', 'Periksa jam kerja'));
  assert.ok(week.can_lock && week.stats.clean === 15 && week.flagged_total === 0);
  await kit.highlight(head.locator('.pbmc-pill--green'));

  await say('Here all the scheduled days have been checked. There is nothing left to fix.',
    'Ở đây các ngày có lịch làm đều đã được kiểm tra. Không còn gì cần sửa.',
    'Semua hari kerja yang dijadwalkan sudah diperiksa. Tidak ada lagi yang perlu diperbaiki.');
  await kit.highlight(page.locator('[data-coach="wf-close-flags"] .pbmc-empty'));

  const handoff = await office.labels(rail.locator('h6'), words('Payroll handoff', 'Chuyển giao tiền lương', 'Payroll handoff'));
  const hours = (index, labels) => office.labels(totals.nth(index).locator(':scope > span'), labels);
  const regular = await hours(0, words('Regular hours', 'Giờ thông thường', 'Regular hours'));
  await say(`Under ${handoff.en}, check ${regular.en}. Our three people worked 120 hours in total.`,
    `Trong ${handoff.vi}, xem ${regular.vi}. Ba người làm tổng cộng 120 giờ.`,
    `Di ${handoff.id}, periksa ${regular.id}. Tiga orang bekerja total 120 jam.`,
    words('Review the payroll totals', 'Xem tổng giờ tính lương', 'Tinjau total jam untuk gaji'));
  assert.equal(week.handoff.regular, 120);
  assert.match(await kit.text(totals.nth(0).locator('b')), /^120[.,]0$/);
  await kit.highlight(totals.nth(0));

  const overtime = await hours(1, words('Overtime', 'Tăng ca', 'Lembur'));
  const bonus = await hours(2, words('Bonus hours', 'Giờ thưởng', 'Jam bonus'));
  await say(`Check ${overtime.en} and ${bonus.en} separately. Both are zero this week.`,
    `Kiểm tra riêng ${overtime.vi} và ${bonus.vi}. Tuần này cả hai đều bằng không.`,
    `Periksa ${overtime.id} dan ${bonus.id} secara terpisah. Keduanya nol minggu ini.`);
  assert.equal(week.handoff.overtime, 0);
  assert.equal(week.handoff.bonus, 0);
  await kit.highlight(totals.nth(1));
  await kit.highlight(totals.nth(2));

  await say('Make sure someone has decided every overtime request and clock correction.',
    'Đảm bảo mọi yêu cầu tăng ca và sửa giờ chấm công đều đã được xử lý.',
    'Pastikan semua permintaan lembur dan koreksi absen sudah diputuskan.');
  assert.deepEqual(week.checklist.filter(item => !item.done).map(item => item.key), ['locks']);
  const locks = week.checklist.findIndex(item => item.key === 'locks');
  await kit.highlight(checks.nth(0));
  await kit.highlight(checks.nth(1));

  await say('Check how many days are still open. Check the dates one last time.',
    'Xem còn bao nhiêu ngày chưa khóa. Kiểm tra ngày một lần nữa.',
    'Lihat berapa hari yang masih terbuka. Periksa lagi tanggalnya.',
    words('Lock the week', 'Khóa tuần', 'Kunci minggu'));
  await kit.highlight(checks.nth(locks));
  await kit.highlight(page.locator('.wfctx-weeklabel'));

  // Read the action span without the icon or the nested help button.
  const lock = rail.locator('button[data-coach="wf-close-lock"]');
  const lockText = await office.labels(lock.locator(':scope > span:nth-child(2)'),
    words('Lock week & send to payroll', 'Khóa tuần và gửi vào bảng lương', 'Lock week & send to payroll'));
  await say(`When everything is correct, click ${lockText.en}.`,
    `Khi mọi thứ đã đúng, bấm ${lockText.vi}.`,
    `Jika semuanya benar, klik ${lockText.id}.`);
  assert.ok(await lock.isEnabled(), 'Week cannot be locked. Check the outstanding items.');
  const result = await office.action('pb.close', 'lock_days', () => kit.tap(lock));
  assert.deepEqual(result.locked, dates);
  const locked = rail.locator('[data-coach="wf-close-locked"]');
  await locked.waitFor();

  await say('Look for Week locked. You can still read these times, but you cannot edit them.',
    'Tìm dòng Tuần bị khóa. Bạn vẫn xem được giờ làm nhưng không thể sửa.',
    'Cari Week locked. Jam kerja tetap bisa dilihat, tetapi tidak bisa diubah.');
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
