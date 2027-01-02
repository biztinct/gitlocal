const assert = require('node:assert/strict');
const { timeGuide, scene, words, nextWeekday } = require('../time-story');

const meta = timeGuide('check-hours-and-download', 'time', 'Time > Hours grid',
  '[data-coach="wf-time"]', words('Check hours and download the sheet',
    'Kiểm tra giờ làm và tải bảng giờ làm', 'Periksa jam kerja dan unduh tabelnya'),
  words(['check hours', 'download hours', 'export the hours grid'],
    ['tải bảng giờ làm', 'xuất giờ làm'],
    ['unduh jam kerja', 'ekspor jam kerja']));

const { downloaded } = require('../pay-story');

async function run(kit) {
  const { at, office, show, tap, click, tab } = scene(kit);
  const model = 'pb.time.review', start = nextWeekday(1, -1), end = nextWeekday(7, -1);
  await tab('Hours grid', 'Bảng giờ làm', words('Choose the week', 'Chọn tuần', 'Pilih minggu'));
  await at('.pbtr-scroll[aria-busy=false]').waitFor();
  await show('.pbtr-segment .active', words('Use the weekly view to check seven days together.',
    'Dùng chế độ tuần để kiểm tra cả bảy ngày.', 'Gunakan tampilan mingguan untuk memeriksa tujuh hari.'));
  const range = ([a, b]) => a === start && b === end;
  const data = await office.action(model, 'get_period', () => tap(at('.pbtr-toolbar > button').first(),
    words('Go back to the last full week.', 'Quay lại tuần trước để xem đủ một tuần.', 'Mundur ke minggu penuh sebelumnya.')), range);
  assert.deepEqual([data.start, data.end, data.totals.normal], [start, end, 120]);
  const lan = data.rows.find(r => r.name === 'Lan Nguyen');
  assert.equal(lan.totals.normal, 40);
  const row = at('.pbtr-table tbody tr').filter({ hasText: lan.name });
  const monday = row.locator('[data-cell$="|' + start + '"]');
  await monday.waitFor();
  await show('.pbtr-date', words('Check the dates before you read the hours.', 'Kiểm tra ngày trước khi xem số giờ.',
    'Periksa tanggal sebelum membaca jam kerja.'), words('Check the totals', 'Kiểm tra tổng giờ', 'Periksa jumlah jam'));
  // Leave room for Monday between the fixed person and total columns.
  const filters = at('.pbtr .pbf-toggle');
  if (await filters.getAttribute('aria-expanded') === 'true') {
    await click(filters, words('Choose @ to give the grid more room.', 'Chọn @ để bảng có thêm chỗ.',
      'Pilih @ agar tabel lebih lebar.'));
    await at('.pbtr .pbf-toggle[aria-expanded=false]').waitFor();
  }
  await row.evaluate(el => el.scrollIntoView({ block: 'center', inline: 'nearest', behavior: 'instant' }));
  await show(row.locator('.pbtr-name'), words('Find Lan Nguyen on the left.', 'Tìm Lan Nguyen bên trái.', 'Cari Lan Nguyen di sebelah kiri.'));
  assert.equal(lan.days[start].normal, 8);
  await show(monday, words('Lan worked eight hours on Monday.', 'Thứ Hai Lan làm tám giờ.', 'Hari Senin Lan bekerja delapan jam.'));
  const total = row.locator('.pbtr-total');
  await total.scrollIntoViewIfNeeded();
  assert.match(await kit.text(total), /\b40\b/);
  await show(total, words('Her five working days add up to forty hours.', 'Năm ngày làm việc của Lan cộng lại là bốn mươi giờ.',
    'Lima hari kerja Lan berjumlah empat puluh jam.'));
  await show('.pbtr-strip > span:nth-child(2)', words('Together the team worked one hundred and twenty regular hours.',
    'Cả nhóm làm tổng cộng một trăm hai mươi giờ thường.', 'Total jam kerja biasa tim adalah seratus dua puluh jam.'),
  words('Download the hours', 'Tải bảng giờ làm', 'Unduh jam kerja'));
  await kit.check('The selected week downloads as the exact workbook returned by the grid', async () => {
    await downloaded(kit.page, () => office.action(model, 'export_view', () => click('.pbtr-toolbar button.primary',
      words('Choose @ to save this view.', 'Chọn @ để lưu bảng đang xem.', 'Pilih @ untuk menyimpan tampilan ini.')), range), (name, bytes, file) => {
      assert.equal(name, file.filename);
      assert.match(name, /\.xlsx$/i);
      assert.equal(bytes.subarray(0, 2).toString(), 'PK');
      assert.ok(bytes.equals(Buffer.from(file.content, 'base64')));
    });
    return true;
  });
}
module.exports = { meta, run };
