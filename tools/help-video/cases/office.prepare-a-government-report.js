const { guide, assert, w } = require('../across-story');

module.exports = guide('prepare-a-government-report', 'compliance', 'filings', '.gov-period input',
  w('Prepare a monthly government report', 'Lập báo cáo tháng cho cơ quan nhà nước', 'Siapkan laporan bulanan untuk pemerintah'),
  w(['prepare a government report', 'prepare statutory reports', 'monthly government filing',
      'file social insurance report'],
    ['lập báo cáo nhà nước', 'chuẩn bị báo cáo theo luật', 'lập báo cáo bảo hiểm xã hội',
      'lập báo cáo bảo hiểm'],
    ['siapkan laporan pemerintah', 'buat laporan wajib', 'laporan bulanan pemerintah',
      'buat laporan BPJS']),
  { 1: w('Find the form', 'Tìm biểu mẫu', 'Cari formulir'),
    4: w('Check the period', 'Kiểm tra kỳ báo cáo', 'Periksa periode'),
    8: w('Send for approval', 'Gửi duyệt', 'Kirim untuk persetujuan') }, [
    w('Choose the month you need. Here we go back one month.', 'Chọn tháng cần báo cáo. Ở đây ta lùi một tháng.', 'Pilih bulan yang diperlukan. Di sini kita mundur satu bulan.'),
    w('Find the list of people taking part in social insurance.', 'Tìm danh sách người tham gia bảo hiểm xã hội.', 'Cari daftar peserta jaminan sosial.'),
    w('Check the form number before opening it.', 'Kiểm tra mã mẫu trước khi mở.', 'Periksa nomor formulir sebelum membukanya.'),
    w('Choose @ to open the form.', 'Chọn @ để mở biểu mẫu.', 'Pilih @ untuk membuka formulir.'),
    w('Check the company. This report is for one company.', 'Kiểm tra công ty. Báo cáo này dành cho một công ty.', 'Periksa perusahaan. Laporan ini untuk satu perusahaan.'),
    w('Check that the period starts on the first day of the month.', 'Kiểm tra kỳ báo cáo bắt đầu từ ngày đầu tháng.', 'Pastikan periode dimulai pada tanggal satu.'),
    w('Check the last day too. Correct either date here.', 'Kiểm tra cả ngày cuối tháng. Bạn có thể sửa ngày ở đây.', 'Periksa juga akhir bulan. Kedua tanggal bisa diubah di sini.'),
    w('Choose @. Our company asks a manager to approve first.', 'Chọn @. Công ty này yêu cầu quản lý duyệt trước.', 'Pilih @. Perusahaan ini meminta persetujuan manajer dahulu.'),
    w('The report is waiting for approval.', 'Báo cáo đang chờ duyệt.', 'Laporan menunggu persetujuan.'),
    w('Keep the reference. Nothing has gone to the authority.', 'Lưu mã tham chiếu. Chưa có gì được gửi cho cơ quan nhà nước.', 'Simpan nomor referensi. Belum ada kiriman ke pemerintah.'),
  ], async ({ at, office, show, fill, click, check }) => {
    const period = at('.gov-period input');
    const initial = await period.inputValue();
    assert.match(initial, /^\d{4}-\d{2}$/);
    const [year, number] = initial.split('-').map(Number);
    const last = new Date(Date.UTC(year, number - 1, 0)).toISOString().slice(0, 10);
    const first = last.slice(0, 7) + '-01';
    await fill(period, last.slice(0, 7));
    const tile = at('.gov-tile').filter({ hasText: 'BHXHDSTK01' });
    await show(tile.locator('.nm'));
    await show(tile.locator('.jb'));
    const scope = await office.action('pb.filing.flow', 'scope', () => click(tile.locator('.gov-gen')),
      ([country, key]) => country === 'VN' && key === 'bhxhdstk01');
    const company = at('.gfw-sec').first().locator('select').first();
    assert.match(await company.locator('option:checked').innerText(), /Sunrise/);
    await show(company);
    const dates = at('.gfw-sec').first().locator('input[type=date]');
    assert.deepEqual(await dates.evaluateAll(nodes => nodes.map(n => n.value)), [first, last]);
    await show(dates.first());
    await show(dates.last());
    const result = await office.action('pb.filing.flow', 'generate',
      () => click('.gfw .pplw-foot [data-coach="cp-gen-go"]', { captionTop: true }),
      ([id, country, key, values]) => id === scope.wizard_id && country === 'VN' && key === 'bhxhdstk01'
        && values.date_from === first && values.date_to === last);
    assert.ok(result.pending && result.reference && !result.done);
    await show('.gfw .pplw-result p');
    const proof = at('.gfw .gfw-msg').filter({ hasText: result.reference });
    await show(proof);
    await check('The same filing is waiting with a reference and no file', async () =>
      !result.artifacts.length && await proof.isVisible() && !await at('.gfw-err').count());
  });
