const assert = require('node:assert/strict');
const { people, nextWeekday } = require('./common');
const { words } = require('../office');

const meta = {
  key: 'office.close-the-time', group: 'Back office', set: 5, role: 'office', shape: 'wide',
  login: people.hr.login, pages: ['/bizapp/action-pb_workforce', 'Workforce > Close'],
  workforceLens: 'close',
  ready: '[data-coach="wf-close"] .pbmc-title',
  title: words('Check and close a week of time', 'Kiểm tra và chốt công một tuần', 'Periksa dan tutup jam kerja mingguan'),
  ask: words(['weekly close', 'close the week', 'lock a week', 'send time to payroll'],
    ['chốt công tuần', 'kiểm tra giờ làm', 'khóa tuần', 'gửi giờ làm để tính lương'],
    ['tutup minggu', 'periksa jam kerja', 'kunci minggu', 'kirim jam kerja ke penggajian']),
};

async function run(kit, { lang, t }) {
  const { page, office } = kit;
  const say = (en, vi, id, chapter) => kit.step(words(en, vi, id), { chapter });
  const dates = Array.from({ length: 7 }, (_, i) => nextWeekday(i + 1, -1));
  const head = page.locator('[data-coach="wf-close"]');
  const rail = page.locator('[data-coach="wf-close-handoff"]');
  const checks = rail.locator('.pbmc-chk');
  const totals = rail.locator('.pbmc-tot');
  const label = async (target, expected) => {
    const actual = await office.labels(target, expected);
    assert.equal(actual[lang], expected[lang]);
    return actual;
  };

  const activeTab = page.locator('[data-coach="wf-tabs"] button[aria-current="page"]');
  const tab = await label(activeTab.locator('.pbms-rail__l'), words('Close', 'Chốt kỳ', 'Tutup'));
  await say(`{ui:${tab.en}} opens on this week. Go back to last week to check a full week.`,
    `{ui:${tab.vi}} mở ở tuần này. Quay lại tuần trước để kiểm tra một tuần trọn vẹn.`,
    `{ui:${tab.id}} menampilkan minggu ini. Kembali ke minggu lalu untuk memeriksa satu minggu penuh.`,
    words('Choose the week', 'Chọn tuần', 'Pilih minggu'));
  await kit.highlight(activeTab, { also: [page.locator('.wfctx-weeklabel')] });

  const back = page.locator('.wfctx-week button.wfctx-nav:has(.wfctx-flip)');
  await say('Click the left arrow to go back one week.',
    'Bấm mũi tên bên trái để quay lại một tuần.',
    'Klik panah kiri untuk mundur satu minggu.');
  // Park the dot beside the outlined arrow and activate it with the keyboard.
  await kit.highlight(back, { preoutline: true });
  const week = await office.action('pb.close', 'get_close_data', () => back.press('Enter'));
  await back.blur();
  assert.deepEqual(week.days.map(day => day.iso), dates);
  assert.ok(week.days.every(day => !day.locked && !day.is_future));
  assert.ok(!week.department_id && week.can_manage_locks);
  assert.deepEqual(week.checklist.filter(item => !item.done).map(item => item.key), ['locks'],
    'Only the locks should be outstanding. Rebuild the office snapshot from the untouched phone seed.');

  // The picker updates before the response replaces the old week's body.
  const number = head.locator('.pbmc-title').filter({ hasText: new RegExp('\\b' + week.week_no + '$') });
  await office.settle(number);
  assert.equal(await kit.text(number), t('Close week', 'Chốt tuần', 'Tutup minggu') + ' ' + week.week_no);
  const chips = head.locator('.pbmc-chip.is-open');
  assert.deepEqual(await chips.evaluateAll(els => els.map(el => el.title.split(' · ')[0])),
    week.days.map(day => day.sublabel));
  await say('Check the number beside {ui:Close week}. You will lock all seven days.',
    'Kiểm tra số tuần ở dòng {ui:Chốt tuần}. Đây là bảy ngày bạn sẽ khóa.',
    'Periksa nomor di samping {ui:Tutup minggu}. Tujuh hari ini akan dikunci bersama.');
  await kit.highlight(number, { also: [head.locator('.pbmc-chips')] });

  await say('Missing clock times? Fix those first. This week has nothing left to fix.',
    'Nếu thiếu giờ chấm công, hãy sửa trước. Tuần này không còn gì cần sửa.',
    'Ada jam absen yang kurang? Perbaiki dulu. Minggu ini semuanya sudah beres.',
    words('Check the hours', 'Kiểm tra giờ làm', 'Periksa jam kerja'));
  assert.ok(week.can_lock && week.stats.clean === 15 && week.flagged_total === 0);
  const clean = page.locator('[data-coach="wf-close-flags"] .pbmc-empty > b');
  assert.equal(await kit.text(clean), t('This week is clean.', 'Tuần này không có vấn đề cần xử lý.',
    'Tidak ada masalah minggu ini.'));
  await kit.highlight(clean, {
    also: [head.locator('.pbmc-pill--green')],
  });

  const handoff = await label(rail.locator('h6'), words('Payroll handoff', 'Chuyển sang tính lương', 'Data untuk penggajian'));
  const hours = (index, labels) => label(totals.nth(index).locator(':scope > span'), labels);
  const regular = await hours(0, words('Regular hours', 'Giờ làm bình thường', 'Jam kerja biasa'));
  await say(`Under {ui:${handoff.en}}, {ui:${regular.en}} shows 120 hours this week.`,
    `Trong {ui:${handoff.vi}}, mục {ui:${regular.vi}} hiển thị 120 giờ trong tuần này.`,
    `Di {ui:${handoff.id}}, {ui:${regular.id}} menunjukkan 120 jam minggu ini.`,
    words('Review the payroll totals', 'Xem tổng giờ tính lương', 'Tinjau total jam untuk gaji'));
  assert.equal(week.handoff.regular, 120);
  assert.match(await kit.text(totals.nth(0).locator('b')), /^120[.,]0$/);
  await kit.highlight(totals.nth(0));

  const overtime = await hours(1, words('Overtime', 'Làm thêm giờ', 'Lembur'));
  const bonus = await hours(2, words('Bonus hours', 'Giờ thưởng', 'Jam bonus'));
  await say(`Check {ui:${overtime.en}} and {ui:${bonus.en}} separately. Both are zero this week.`,
    `Kiểm tra riêng {ui:${overtime.vi}} và {ui:${bonus.vi}}. Tuần này cả hai đều bằng không.`,
    `Periksa {ui:${overtime.id}} dan {ui:${bonus.id}} secara terpisah. Keduanya nol minggu ini.`);
  assert.equal(week.handoff.overtime, 0);
  assert.equal(week.handoff.bonus, 0);
  await kit.highlight(totals.nth(1), { also: [totals.nth(2)] });

  await say('Check that all overtime requests and clock corrections have a decision.',
    'Kiểm tra xem tất cả yêu cầu làm thêm giờ và sửa giờ chấm công đã được xử lý chưa.',
    'Pastikan semua pengajuan lembur dan koreksi absensi sudah diproses.');
  assert.equal(await kit.text(checks.nth(0)), t('Overtime all decided', 'Đã xử lý tất cả yêu cầu làm thêm giờ',
    'Semua pengajuan lembur sudah diproses'));
  assert.equal(await kit.text(checks.nth(1)), t('Corrections all decided', 'Đã xử lý tất cả yêu cầu sửa giờ chấm công',
    'Semua koreksi absensi sudah diproses'));
  const locks = week.checklist.findIndex(item => item.key === 'locks');
  await kit.highlight(checks.nth(0), { also: [checks.nth(1)] });

  await say('Check how many days are still unlocked. Check the dates one last time.',
    'Xem còn bao nhiêu ngày chưa khóa. Kiểm tra ngày một lần nữa.',
    'Lihat berapa hari yang belum dikunci. Periksa lagi tanggalnya.',
    words('Lock the week', 'Khóa tuần', 'Kunci minggu'));
  await kit.highlight(checks.nth(locks), { also: [page.locator('.wfctx-weeklabel')] });

  // Read the action span without the icon or the nested help button.
  const lock = rail.locator('button[data-coach="wf-close-lock"]');
  const lockText = await label(lock.locator(':scope > span:nth-child(2)'),
    words('Lock week & send to payroll', 'Khóa tuần và chuyển sang tính lương', 'Kunci minggu dan kirim ke bagian penggajian'));
  await say(`When everything is correct, click {ui:${lockText.en}}.`,
    `Khi mọi thứ đã đúng, bấm {ui:${lockText.vi}}.`,
    `Jika semuanya benar, klik {ui:${lockText.id}}.`);
  assert.ok(await lock.isEnabled(), 'Week cannot be locked. Check the outstanding items.');
  const result = await office.action('pb.close', 'lock_days', () => kit.tap(lock));
  assert.deepEqual(result.locked, dates);
  const locked = rail.locator('[data-coach="wf-close-locked"]');
  await locked.waitFor();

  const state = await label(locked.locator('b'), words('Week locked', 'Đã khóa tuần', 'Minggu sudah dikunci'));
  await say(`Look for {ui:${state.en}}. You cannot edit these times unless you reopen the week.`,
    `Tìm dòng {ui:${state.vi}}. Bạn chỉ sửa được giờ làm nếu mở lại tuần này.`,
    `Cari {ui:${state.id}}. Jam kerja hanya bisa diubah jika Anda membuka kembali minggu ini.`);
  await kit.highlight(locked);
  await kit.check('All seven dates are locked on screen and after reading the week again', async () => {
    const saved = await office.call('pb.close', 'get_close_data', [], { week_start: dates[0] });
    assert.deepEqual(saved.days.map(day => day.iso), dates);
    assert.equal(await kit.text(locked.locator('b')), state[lang]);
    assert.ok(saved.checklist.every(item => item.done));
    return saved.all_locked && saved.days.every(day => day.locked) &&
      await head.locator('.pbmc-chip.is-locked').count() === 7 && await checks.count() === saved.checklist.length &&
      await rail.locator('.pbmc-chk.is-done').count() === saved.checklist.length;
  });
}

module.exports = { meta, run };
