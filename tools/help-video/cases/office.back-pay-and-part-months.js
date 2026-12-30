const assert = require('node:assert/strict');
const { pay, words: w, steps, openLine } = require('../pay-story');

const meta = pay('back-pay-and-part-months', 'adjust', 'Adjust', '.pbl-card .nm:has-text("Minh Tran")',
  w('Check back pay and part-month pay', 'Kiểm tra lương truy lĩnh và lương theo tỷ lệ', 'Periksa rapel dan gaji prorata'),
  w(['check back pay', 'check part month pay', 'review retro pay', 'check prorated pay'],
    ['kiểm tra lương truy lĩnh', 'kiểm tra lương theo tỷ lệ', 'xem lương hồi tố'],
    ['periksa rapel', 'cek gaji prorata', 'periksa gaji sebagian bulan']));

async function run(kit) {
  const { page, office } = kit;
  const { say, show, click } = steps(kit);
  const explain = (target, text, chapter) => show(target, text, chapter, { park: true });
  await say(page.locator('.pbl-tab.is-on'), w('In {ui:Adjust}, start with {ui:Retro} for changes to earlier pay.',
    'Trong {ui:Điều chỉnh}, xem {ui:Hồi tố} để kiểm tra lương kỳ trước.',
    'Di {ui:Adjust}, buka {ui:Retro} untuk memeriksa perubahan gaji terdahulu.'),
  w('Check back pay', 'Kiểm tra truy lĩnh', 'Periksa rapel'));
  const retro = await openLine(kit, 'pb.retro', 'Minh Tran',
    w('Open Minh’s entry to check his basic salary.', 'Mở dòng của Minh để kiểm tra lương cơ bản.', 'Buka baris Minh untuk memeriksa gaji pokok.'));
  await explain(await retro.field(2, 0), w('Check which earlier period the change covers.',
    'Kiểm tra kỳ lương cần điều chỉnh.', 'Periksa periode yang dikoreksi.'));
  await show(await retro.field(3, 0, 17500000), w('Compare the old amount with the corrected amount.',
    'So sánh số tiền cũ với số tiền đúng.', 'Bandingkan jumlah lama dengan jumlah yang benar.'),
  undefined, { park: true, also: [await retro.field(3, 1, 18000000)] });
  await explain(await retro.field(3, 2, 500000), w('The difference is five hundred thousand dong in Minh’s favour.',
    'Minh được tính thêm năm trăm nghìn đồng.', 'Selisihnya lima ratus ribu dong untuk Minh.'));
  await kit.step(w('Close the details to check a change within a month.',
    'Đóng chi tiết để xem thay đổi trong tháng.', 'Tutup rincian untuk memeriksa perubahan di tengah bulan.'),
  { chapter: w('Find part-month pay', 'Xem lương theo tỷ lệ', 'Cari gaji prorata') });
  await kit.tap(retro.drawer.locator('.wfdr-x'), { keyboard: true });
  await retro.drawer.waitFor({ state: 'hidden' });
  const rows = await office.action('pb.proration', 'get_page', () => click(page.locator('.pbl-tab').nth(1),
    w('Choose @.', 'Chọn @.', 'Pilih @.')));
  assert.ok(rows.rows.some(r => r.title === 'Mai Le'));
  const part = await openLine(kit, 'pb.proration', 'Mai Le',
    w('Open Mai’s entry. Her pay starts partway through the month.',
      'Mở dòng của Mai. Lương bắt đầu từ giữa tháng.', 'Buka baris Mai. Gajinya dimulai di tengah bulan.'));
  await explain(await part.field(2, 0), w('Start with the date the rate changed.',
    'Xem ngày bắt đầu mức lương mới.', 'Periksa tanggal mulai tarif baru.'),
  w('Check the days and amount', 'Kiểm tra ngày và số tiền', 'Periksa hari dan jumlah'));
  const days = part.detail.sections[2].fields[3].value;
  assert.ok(days >= 28 && days <= 31);
  await explain(await part.field(2, 4, 10), w('The first ten calendar days were at the old rate of zero.',
    'Mười ngày đầu tháng có mức lương bằng không.', 'Sepuluh hari pertama memakai tarif lama sebesar nol.'));
  await explain(await part.field(2, 5, days - 10), w('Only the remaining days count at the new rate.',
    'Chỉ những ngày còn lại tính theo mức mới.', 'Hanya sisa hari yang memakai tarif baru.'));
  const total = Math.round(18000000 * (days - 10) / days);
  await explain(await part.field(3, 2, total), w('Divide monthly pay by days in the month. Multiply by the days paid.',
    'Chia lương tháng cho số ngày trong tháng rồi nhân số ngày được trả.',
    'Bagi gaji dengan jumlah hari sebulan. Kalikan dengan hari yang dibayar.'));
  await kit.check('The back pay and part-month figures match both saved entries', async () => {
    for (const [model, { detail }] of [['pb.retro', retro], ['pb.proration', part]]) {
      const saved = await office.call(model, 'get_detail', [detail.id]);
      assert.deepEqual(saved.sections, detail.sections);
    }
    const amounts = part.detail.sections[3].fields;
    return amounts[0].value === 0 && amounts[1].value === 18000000;
  });
}

module.exports = { meta, run };
