const assert = require('node:assert/strict');
const { pay, words: w, steps, downloaded, payRunName } = require('../pay-story');

const meta = pay('download-the-bank-file', 'deliver', 'Pay out > Money out', '.pbpd-run-card .nm:has-text("Sunrise ·")',
  w('Download the bank file', 'Tải tệp ngân hàng', 'Unduh berkas bank'),
  w(['download bank file', 'prepare a bank file', 'download the bank file'], ['tải tệp ngân hàng', 'tải file ngân hàng'],
    ['unduh berkas bank', 'unduh file bank', 'siapkan file bank']));

async function run(kit) {
  const { page, office } = kit;
  const { say, click } = steps(kit);
  const model = 'pb.pay.delivery';
  const card = page.locator('.pbpd-run-card').filter({ hasText: payRunName(kit.lang) });
  await say(card.locator('.nm'), w('In {ui:Pay out}, find the approved run for this month.',
    'Trong {ui:Chi trả}, tìm đợt lương tháng này đã duyệt.', 'Di {ui:Pay out}, cari penggajian bulan ini yang disetujui.'),
  w('Choose the run', 'Chọn đợt lương', 'Pilih penggajian'));
  const data = await office.action(model, 'get_delivery_data', () => say(card.locator('.pd'),
    w('Check the dates and open the run.', 'Kiểm tra ngày rồi mở đợt lương.', 'Periksa tanggal lalu buka penggajian.'), undefined, true));
  assert.ok(data.run.approved && data.run.headcount === 3 && !data.bank_file.exists && data.bank_file.fast_lane);
  assert.deepEqual([data.validation.eligible, data.validation.excluded_count], [3, 0]);
  if (kit.lang === 'vi') {
    const heading = page.locator('.pbpd-lane.money .lane-h .ttl');
    await heading.waitFor();
    assert.equal(await kit.text(heading), 'Tiền chi ra');
  }
  const bank = page.locator('[data-coach="dl-bank"]');
  await say(bank.locator('.card-h .ttl'), w('Find the bank file. This is separate from sending payslips.',
    'Tìm tệp ngân hàng. Việc gửi phiếu lương là bước riêng.', 'Cari berkas bank. Pengiriman slip gaji terpisah.'),
  w('Check the payments', 'Kiểm tra khoản chi', 'Periksa pembayaran'));
  await say(bank.locator('.c.ok'), w('All three payslips are ready for payment.',
    'Cả ba phiếu lương đã sẵn sàng để trả.', 'Ketiga slip siap dibayar.'));
  await say(bank.locator('.c.excl'), w('No one is left out. Check any missing bank details here first.',
    'Không ai bị bỏ sót. Nếu thiếu thông tin ngân hàng, hãy kiểm tra trước.',
    'Tidak ada yang terlewat. Periksa dahulu jika ada data bank yang kurang.'));
  await say(bank.locator('.pbpd-banks .active'), w('Check that the selected layout matches your bank.',
    'Kiểm tra mẫu đã chọn có đúng ngân hàng không.', 'Pastikan format terpilih sesuai dengan bank Anda.'));
  await say(bank.locator('.pbpd-field input'), w('Enter the company account if your bank needs it.',
    'Nhập tài khoản công ty nếu ngân hàng yêu cầu.', 'Masukkan rekening perusahaan jika bank memerlukannya.'));
  const prepared = await office.action(model, 'prepare_bank_file', () => click(bank.locator(':scope > button.pbpd-btn'),
    w('Choose @.', 'Chọn @.', 'Pilih @.'),
    w('Save the approved file', 'Lưu tệp đã duyệt', 'Simpan berkas yang disetujui')),
  args => args[0] === data.run.id && args[1] === 'vietcombank');
  assert.ok(prepared.downloadable && !prepared.released && prepared.byte_size > 0);
  assert.deepEqual([prepared.row_count, prepared.control_total, prepared.excluded_count], [3, 50155500, 0]);
  await say(bank.locator('.pbpd-file .sub'), w('Check the number of payments and the total against the run.',
    'Đối chiếu số khoản trả và tổng tiền với đợt lương.', 'Cocokkan jumlah pembayaran dan total dengan penggajian.'));
  const saveFile = () => office.action(model, 'download_bank_file', () => click(bank.locator('.pbpd-file button'),
    w('Choose @.', 'Chọn @.', 'Pilih @.')), args => args[0] === data.run.id);
  const refreshed = await office.action(model, 'get_delivery_data', () =>
    downloaded(page, saveFile, (name, bytes, action) => {
      assert.equal(action.type, 'ir.actions.act_url');
      assert.equal(bytes.length, prepared.byte_size);
      assert.ok(name === prepared.filename, 'Unexpected bank filename');
    }), args => args[0] === data.run.id);
  assert.equal(refreshed.bank_file.filename, prepared.filename);
  const filename = bank.locator('.pbpd-file .meta .nm');
  await office.settle(filename);
  assert.equal(await kit.text(filename), prepared.filename);
  await say(filename, w('Keep the downloaded file safe. No money has been sent.',
    'Cất tệp vừa tải ở nơi an toàn. Tiền vẫn chưa được chuyển.',
    'Simpan berkas unduhan dengan aman. Uang belum dikirim.'));
  await kit.check('The same approved file was saved without releasing money', async () => {
    const file = (await office.call(model, 'get_delivery_data', [data.run.id])).bank_file;
    return file.downloadable && file.filename === prepared.filename && file.request_id === prepared.request_id && !file.released;
  });
}

module.exports = { meta, run };
