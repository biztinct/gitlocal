const { guide, assert, w } = require('../across-story');
const { downloaded, payRunName } = require('../pay-story');

const runTitle = lang => '.pbp-card-name:text-is("' + payRunName(lang) + '")';
module.exports = guide('download-the-payroll-report', 'pay', 'results', ['en', 'vi'].map(runTitle).join(', '),
  w('Download the monthly payroll report', 'Tải báo cáo lương tháng', 'Unduh laporan gaji bulanan'),
  w(['download a payroll report', 'export monthly payroll reports', 'download the pay report'],
    ['tải báo cáo lương', 'xuất báo cáo tiền lương', 'tải bảng lương tháng'],
    ['unduh laporan gaji', 'ekspor laporan penggajian', 'unduh laporan penggajian bulanan']),
  { 1: w('Choose the month', 'Chọn tháng', 'Pilih bulan'),
    5: w('Check the list', 'Kiểm tra danh sách', 'Periksa daftar'),
    9: w('Save the file', 'Lưu tệp', 'Simpan berkas') }, [
    w('In payroll results, find the run you need.', 'Trong kết quả lương, tìm kỳ lương bạn cần.', 'Di hasil penggajian, cari periode yang diperlukan.'),
    w('Check the start and end dates on the card.', 'Kiểm tra ngày bắt đầu và ngày kết thúc trên thẻ.', 'Periksa tanggal awal dan akhir pada kartu.'),
    w('Note the number of people in this run.', 'Ghi nhớ số người trong kỳ lương này.', 'Perhatikan jumlah orang dalam periode ini.'),
    w('Choose @ to see the figures.', 'Chọn @ để xem số liệu.', 'Pilih @ untuk melihat angkanya.'),
    w('Find the column for basic pay. We will check its total later.', 'Tìm cột lương cơ bản. Lát nữa ta sẽ kiểm tra tổng cột này.', 'Cari kolom gaji pokok. Nanti kita periksa jumlahnya.'),
    w('Include every department for the company report.', 'Chọn tất cả phòng ban để lấy báo cáo toàn công ty.', 'Sertakan semua departemen untuk laporan perusahaan.'),
    w('Each row shows one person’s pay.', 'Mỗi dòng là lương của một người.', 'Setiap baris menunjukkan gaji satu orang.'),
    w('Check the count against the run. All three are here.', 'Đối chiếu với kỳ lương. Có đủ ba người.', 'Cocokkan dengan jumlah awal. Ketiganya ada di sini.'),
    w('Choose @. Keep the file in a private folder.', 'Chọn @. Lưu tệp vào thư mục riêng.', 'Pilih @. Simpan berkas di folder pribadi.'),
    w('Use this total to check your downloaded figures.', 'Dùng tổng này để kiểm tra số liệu đã tải.', 'Gunakan total ini untuk memeriksa angka yang diunduh.'),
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
    let verified = false;
    await downloaded(page, () => office.action(model, 'export_grid',
      () => click('[data-coach="rs-head"] .primary'), args => args[0] === grid.run.id),
    (name, data, reply) => {
      verified = reply.ok && name.endsWith('.xlsx') && data.subarray(0, 2).toString() === 'PK' &&
        data.equals(Buffer.from(reply.file_b64, 'base64'));
      assert.ok(verified);
    });
    const total = at('.pbr-totals td').first();
    await show(total);
    await check('Excel download matches this run and its basic pay total', async () =>
      verified && grid.columns[0].code === 'BASIC' && grid.totals.BASIC > 0 &&
      Number((await total.innerText()).replace(/\D/g, '')) === grid.totals.BASIC);
  });
