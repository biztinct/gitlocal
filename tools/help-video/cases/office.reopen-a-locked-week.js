const assert = require('node:assert/strict');
const { timeGuide, scene, words, nextWeekday } = require('../time-story');

const meta = timeGuide('reopen-a-locked-week', 'close', 'Close',
  '[data-coach="wf-close"] .pbmc-title', words('Reopen a locked week',
    'Mở lại tuần đã khóa', 'Buka kembali minggu yang dikunci'),
  words(['reopen a week', 'unlock a week'],
    ['mở lại tuần', 'mở khóa tuần'],
    ['buka kembali minggu', 'buka kunci minggu']));

async function run(kit, { t }) {
  const { at, office, show, click, tap, enter } = scene(kit);
  const days = Array.from({ length: 7 }, (_, i) => nextWeekday(i + 1, -1));
  const reason = t('Check a reported clock error', 'Kiểm tra giờ chấm công được báo sai');
  const week = await office.action('pb.close', 'get_close_data', () => tap('.wfctx-week button.wfctx-nav:has(.wfctx-flip)',
    words('In Close, go back to last week.', 'Trong Chốt kỳ, quay lại tuần trước.', 'Di Close, kembali ke minggu lalu.'),
    words('Find the locked week', 'Tìm tuần đã khóa', 'Cari minggu terkunci'), { keyboard: true }),
  (_, kw) => kw.week_start === days[0]);
  assert.deepEqual(week.days.map(d => d.iso), days);
  assert.ok(week.all_locked && week.can_manage_locks && !week.department_id);
  await at('.pbmc-reopen').waitFor();
  assert.equal(await at('.pbmc-chip.is-locked').count(), 7);
  await show('.pbmc-chips', words('Check the dates. All seven days are locked.',
    'Kiểm tra ngày. Cả bảy ngày đều đã khóa.', 'Periksa tanggal. Ketujuh hari terkunci.'));
  await show('[data-coach="wf-close-locked"] b', words('Check with payroll before changing a week they already have.',
    'Trao đổi với bộ phận lương trước khi sửa tuần đã gửi.', 'Hubungi tim penggajian sebelum mengubah minggu yang sudah dikirim.'));
  await click('.pbmc-reopen', words('Choose @ here to open the whole week.', 'Chọn @ ở đây để mở cả tuần.',
    'Pilih @ di sini untuk membuka seluruh minggu.'), words('Explain the change', 'Nêu lý do', 'Jelaskan perubahan'));
  await show('.pbmc-modal h5', words('Check the week once more before you continue.',
    'Kiểm tra lại tuần trước khi tiếp tục.', 'Periksa lagi minggunya sebelum melanjutkan.'));
  await enter('.pbmc-modal textarea', reason, words('Write the reason so payroll knows what to check.',
    'Ghi lý do để bộ phận lương biết cần kiểm tra gì.', 'Tulis alasannya agar tim penggajian tahu yang perlu diperiksa.'));
  const result = await office.action('pb.close', 'unlock_days', () => click('.pbmc-modal .pbmc-b--warn',
    words('Choose @. Some companies require approval first.', 'Chọn @. Một số công ty cần phê duyệt trước.',
      'Pilih @. Beberapa perusahaan memerlukan persetujuan dahulu.'),
    words('Check the result', 'Kiểm tra kết quả', 'Periksa hasil')),
  ([dates, note]) => dates.join() === days.join() && note === reason);
  assert.deepEqual(result.unlocked, days);
  await at('[data-coach="wf-close-lock"]').waitFor();
  await show('.pbmc-chips', words('Here all seven locks have gone. You can now correct the times.',
    'Cả bảy ngày đã mở. Bây giờ bạn có thể sửa giờ.', 'Ketujuh hari sudah terbuka. Sekarang jam bisa diperbaiki.'));
  await show('[data-coach="wf-close-lock"]', words('After the correction, check the totals and lock the week again.',
    'Sau khi sửa, kiểm tra tổng giờ rồi khóa lại tuần.', 'Setelah diperbaiki, periksa total lalu kunci lagi minggu ini.'));
  await kit.check('The seven days are open and the hours have not changed', async () => {
    const saved = await office.call('pb.close', 'get_close_data', [], { week_start: days[0] });
    assert.deepEqual(saved.days.map(d => d.iso), days);
    return saved.days.every(d => !d.locked) && await at('.pbmc-chip.is-open').count() === 7 &&
      saved.handoff.regular === week.handoff.regular;
  });
}
module.exports = { meta, run };
