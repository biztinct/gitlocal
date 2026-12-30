const assert = require('node:assert/strict');
const { story, workforce, cues, words } = require('../office-story');
const { nextWeekday } = require('./common');

const meta = story('approve-overtime', workforce('overtime', 'Overtime',
  '[data-coach="wf-ot-filters"] button.pbf-toggle'),
words('Approve an overtime request', 'Duyệt yêu cầu tăng ca', 'Setujui pengajuan lembur'),
words(['approve overtime', 'approve an overtime request'], ['duyệt tăng ca', 'duyệt yêu cầu làm thêm giờ'],
  ['setujui lembur', 'menyetujui pengajuan lembur']));

const lanCard = page => page.locator('[data-coach="wf-ot-queue"] .ot-card')
  .filter({ has: page.locator('button.nm').filter({ hasText: /^Lan\s+Nguyen$/ }) });

// The desk and its filtered queue load separately. Use the same built-in
// waiting view in either language before looking for a request.
meta.readyTimeout = 60000;
meta.prepare = async office => {
  const { page } = office;
  const waiting = page.locator('.wf-stage.todo');
  await waiting.press('Enter');
  await waiting.blur();
  const toggle = page.locator(meta.ready);
  if (await toggle.getAttribute('aria-expanded') === 'true') {
    await toggle.press('Enter');
    await page.locator(meta.ready + '[aria-expanded="false"]').waitFor();
    await toggle.blur();
  }
  await lanCard(page).locator('button.nm').waitFor({ timeout: 45000 });
  await office.settle(waiting);
};

async function run(kit, { t }) {
  const { page, office } = kit;
  const { say, click } = cues(kit);
  const row = lanCard(page);
  const dialog = page.locator('.pbot-modal.wf-check');
  const detail = dialog.locator('.m-b');
  const date = nextWeekday(3, -1);
  await say(page.locator('.wf-stage.todo'), words(
    'In Overtime, start with requests waiting for a decision.',
    'Trong Làm thêm giờ, xem những yêu cầu đang chờ quyết định.',
    'Di Overtime, lihat pengajuan yang menunggu keputusan.'), words('Find the request', 'Tìm yêu cầu', 'Cari pengajuan'));
  await say(row.locator('.who'), words('Check the name and the day worked.',
    'Kiểm tra tên và ngày làm việc.', 'Periksa nama dan tanggal kerja.'));
  assert.ok((await kit.text(row.locator('.dt'))).includes(date));
  await kit.step(words('Click Lan Nguyen to open her request.', 'Bấm Lan Nguyen để mở yêu cầu.',
    'Klik Lan Nguyen untuk membuka pengajuannya.'));
  await kit.tap(row.locator('button.nm'));
  await say(detail.locator(':scope > b'), words('Check the date and hours. Lan asked for two extra hours.',
    'Kiểm tra ngày và số giờ. Lan xin làm thêm hai giờ.', 'Periksa tanggal dan jam. Lan meminta dua jam lembur.'),
  words('Check the hours', 'Kiểm tra số giờ', 'Periksa jam'));
  assert.match(await kit.text(detail.locator(':scope > b')), /\b2\b/);
  const reason = detail.locator(':scope > p').first();
  assert.equal(await kit.text(reason), t('Finish the stock count', 'Kiểm kê hàng cuối ngày'));
  await say(reason, words('Read the reason. Lan stayed to finish counting stock.',
    'Đọc lý do. Lan ở lại để kiểm kê hàng cuối ngày.', 'Baca alasannya. Lan menyelesaikan penghitungan stok.'));
  await say(detail.locator('.wf-split'), words('Here both hours count as regular overtime.',
    'Cả hai giờ đều được tính là giờ tăng ca thông thường.', 'Kedua jam ini dihitung sebagai lembur biasa.'));
  assert.equal((await detail.locator('.wf-warning').count()), 0);
  await click(dialog.locator('.m-h button'), words('Choose @ to return to the list.', 'Chọn @ để về danh sách.',
    'Pilih @ untuk kembali ke daftar.'), undefined, { keyboard: true });
  await dialog.waitFor({ state: 'hidden' });
  await say(row.locator('.split'), words('Compare the hours requested with the hours you are about to approve.',
    'So sánh số giờ yêu cầu với số giờ sắp duyệt.', 'Bandingkan jam yang diminta dan yang akan disetujui.'),
  words('Approve the request', 'Duyệt yêu cầu', 'Setujui pengajuan'));
  assert.equal(await kit.text(row.locator('.ap')), '2h');
  const reply = await office.action('pb.ot.desk', 'act', () =>
    click(row.locator('.acts button.primary'), words('Click @ on Lan’s row.', 'Bấm @ ở dòng của Lan.', 'Klik @ pada baris Lan.')));
  assert.equal(reply.results.length, 1);
  const result = reply.results[0];
  assert.equal(result.ok, true);
  await row.waitFor({ state: 'hidden' });
  const ready = page.locator('.wf-stage.ready');
  await kit.step(words('Open {ui:Processed} to see where the hours went.', 'Mở {ui:Đã xử lý} để xem số giờ vừa duyệt.',
    'Buka {ui:Processed} untuk melihat hasilnya.'), { chapter: words('Check the result', 'Xem kết quả', 'Periksa hasil') });
  await page.locator('.o_notification:visible').first().waitFor({ state: 'hidden' });
  await kit.tap(ready, { keyboard: true });
  await say(row.locator('.stchip'), words('Lan’s hours are approved. Payroll can now use them.',
    'Giờ làm thêm của Lan đã được duyệt để tính lương.', 'Jam lembur Lan sudah disetujui dan bisa dihitung dalam gaji.'));
  await kit.check('The same two hours were approved for Lan', async () => {
    const [saved] = await office.call('hr.overtime.request', 'read', [[result.id],
      ['employee_id', 'date', 'state', 'approved_hours', 'bonus_hours']]);
    return saved.employee_id[1] === 'Lan Nguyen' && saved.date === date && saved.state === 'approved'
      && saved.approved_hours === 2 && saved.bonus_hours === 0;
  });
}
module.exports = { meta, run };
