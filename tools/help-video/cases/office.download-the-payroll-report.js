const { guide, assert, w } = require('../across-story');
const { downloaded, payRunName } = require('../pay-story');

const runTitle = lang => '.pbp-card-name:text-is("' + payRunName(lang) + '")';
module.exports = guide('download-the-payroll-report', 'pay', 'results', ['en', 'vi'].map(runTitle).join(', '),
  w('Download the monthly payroll report', 'Tải báo cáo lương tháng', 'Unduh laporan gaji bulanan'),
  w(['download a payroll report', 'export monthly payroll reports', 'download the pay report',
      'export payroll to Excel', 'download the salary report'],
    ['tải báo cáo lương', 'xuất báo cáo tiền lương', 'tải bảng lương tháng',
      'xuất bảng lương ra Excel'],
    ['unduh laporan gaji', 'ekspor laporan penggajian', 'unduh laporan penggajian bulanan',
      'ekspor penggajian ke Excel']),
  { 1: w('Choose the month', 'Chọn tháng', 'Pilih bulan'),
    5: w('Check the list', 'Kiểm tra danh sách', 'Periksa daftar'),
    9: w('Save the file', 'Lưu tệp', 'Simpan berkas') }, [
    w('In payroll results, find the run you need.', 'Trong kết quả lương, tìm kỳ lương bạn cần.', 'Di hasil penggajian, cari periode yang diperlukan.'),
    w('Check the start and end dates on the card.', 'Kiểm tra ngày bắt đầu và ngày kết thúc trên thẻ.', 'Periksa tanggal awal dan akhir pada kartu.'),
    w('Note the number of people in this run.', 'Ghi nhớ số người trong kỳ lương này.', 'Perhatikan jumlah orang dalam periode ini.'),
    w('Point at the card. Choose @ when it appears.', 'Trỏ vào thẻ. Chọn @ khi nút này hiện ra.', 'Arahkan penunjuk ke kartu. Pilih @ saat muncul.'),
    w('Find the column for basic pay. We will check its total later.', 'Tìm cột lương cơ bản. Lát nữa ta sẽ kiểm tra tổng cột này.', 'Cari kolom gaji pokok. Nanti kita periksa jumlahnya.'),
    w('Include every department for the company report.', 'Chọn tất cả phòng ban để lấy báo cáo toàn công ty.', 'Sertakan semua departemen untuk laporan perusahaan.'),
    w('Each row shows one person’s pay.', 'Mỗi dòng là lương của một người.', 'Setiap baris menunjukkan gaji satu orang.'),
    w('Check the count against the run. All three are here.', 'Đối chiếu với kỳ lương. Có đủ ba người.', 'Cocokkan dengan jumlah awal. Ketiganya ada di sini.'),
    w('Note the total basic pay so you can check your file.', 'Ghi lại tổng lương cơ bản để đối chiếu với tệp.', 'Catat total gaji pokok untuk memeriksa berkas Anda.'),
    w('Choose @. Keep the file in a private folder.', 'Chọn @. Lưu tệp vào thư mục riêng.', 'Pilih @. Simpan berkas di folder pribadi.'),
    w('This message confirms the Excel export.', 'Thông báo này xác nhận đã xuất tệp Excel.', 'Pesan ini mengonfirmasi ekspor Excel.'),
  ], async ({ page, office, at, lang, kit, show, click, check }) => {
    const card = at('.pbp-card').filter({ has: at(runTitle(lang)) });
    await show(card.locator('.pbp-card-name'));
    await show(card.locator('.pbp-card-period'));
    await show(card.locator('.pbp-stat:not(.r)'));
    await kit.moveOfficePointer(card.locator('.pbp-card-name'));
    await office.settle(card.locator('.pbp-open'), { afterMove: true });
    const model = 'pb.payrun.results';
    const grid = await office.action(model, 'get_grid', () => click(card.locator('.pbp-open'), { keyboard: false }));
    assert.deepEqual([grid.run.name, grid.row_count], [payRunName(lang), 3]);
    const search = at('.pbr-search');
    assert.equal(await search.inputValue(), '');
    assert.equal(grid.columns[0].code, 'BASIC');
    await show('.pbr-col:has(.pbr-col-code:text-is("BASIC"))');
    const department = at('[data-coach="rs-department"] select');
    assert.equal(await department.evaluate(el => el.selectedIndex), 0);
    await show(department);
    await show('.pbr-row .pbr-emp-name:text-is("Lan Nguyen")');
    await show('.pbr-count');
    const total = at('.pbr-totals td').first();
    await show(total);
    let verified = false;
    await downloaded(page, () => office.action(model, 'export_grid',
      () => click('[data-coach="rs-head"] .primary'), args => args[0] === grid.run.id),
    (name, data, reply) => {
      verified = reply.ok && name.endsWith('.xlsx') && data.subarray(0, 2).toString() === 'PK' &&
        data.equals(Buffer.from(reply.file_b64, 'base64'));
      assert.ok(verified);
    });
    // The cue runner also uses this locator relative to each notification.
    const notice = at('.o_notification_content').filter({ hasText: /Excel/i });
    await at('.o_notification:has(.o_notification_bar.bg-success)').filter({ has: notice }).waitFor();
    await notice.hover();
    await show(notice, { receipt: true });
    await check('Excel download matches this run and its basic pay total', async () =>
      verified && await notice.isVisible() && grid.columns[0].code === 'BASIC' && grid.totals.BASIC > 0 &&
      Number((await total.innerText()).replace(/\D/g, '')) === grid.totals.BASIC);
  });
