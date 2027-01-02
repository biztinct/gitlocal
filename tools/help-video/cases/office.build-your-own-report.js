const { guide, assert, w } = require('../across-story');

module.exports = guide('build-your-own-report', 'insights', 'report_builder', '.pbrb-home .pbrb-primary',
  w('Build and save your own report', 'Tự tạo và lưu báo cáo', 'Buat dan simpan laporan sendiri'),
  w(['build my own report', 'create custom reports', 'choose report columns',
      'build a report'],
    ['tự tạo báo cáo', 'tạo báo cáo tùy chỉnh', 'chọn cột báo cáo',
      'tạo báo cáo riêng'],
    ['buat laporan sendiri', 'buat laporan khusus', 'pilih kolom laporan',
      'susun laporan sendiri']),
  { 1: w('Pick columns', 'Chọn cột', 'Pilih kolom'),
    5: w('Filter by name', 'Lọc theo tên', 'Saring menurut nama'),
    9: w('Save and find it', 'Lưu và tìm lại', 'Simpan dan cari kembali') }, [
    w('Choose @ to start with a blank report.', 'Chọn @ để tạo báo cáo trống.', 'Pilih @ untuk memulai laporan kosong.'),
    w('Choose one row for each person.', 'Chọn mỗi người một dòng.', 'Pilih satu baris untuk setiap orang.'),
    w('Add @ as your first column.', 'Thêm @ làm cột đầu tiên.', 'Tambahkan @ sebagai kolom pertama.'),
    w('Choose @ to see where each person works.', 'Chọn @ để xem mỗi người làm ở đâu.', 'Pilih @ untuk melihat bagian setiap orang.'),
    w('Choose @ to narrow the list.', 'Chọn @ để thu gọn danh sách.', 'Pilih @ untuk mempersempit daftar.'),
    w('Filter on the name column.', 'Lọc theo cột tên.', 'Saring berdasarkan kolom nama.'),
    w('Enter Lan to find names containing those letters.', 'Nhập Lan để tìm tên có các chữ này.', 'Ketik Lan untuk mencari nama dengan huruf tersebut.'),
    w('Choose @ and check who remains.', 'Chọn @ rồi kiểm tra kết quả.', 'Pilih @ dan periksa siapa yang tersisa.'),
    w('Give the report a name you will recognise.', 'Đặt tên dễ nhớ cho báo cáo.', 'Beri nama yang mudah dikenali.'),
    w('Choose @ to keep these columns and this filter.', 'Chọn @ để lưu các cột và bộ lọc.', 'Pilih @ untuk menyimpan kolom dan filter ini.'),
    w('Go back to the list of reports.', 'Quay lại danh sách báo cáo.', 'Kembali ke daftar laporan.'),
    w('Here is your saved report. Open it to run it again.', 'Đây là báo cáo đã lưu. Mở để chạy lại.', 'Ini laporan tersimpan Anda. Buka untuk menjalankannya lagi.'),
  ], async ({ at, office, lang, show, tap, click, fill, check }) => {
    const model = 'pb.report.builder';
    const title = lang === 'vi' ? 'Phòng ban của Lan' : 'Lan’s department';
    await click('.pbrb-home .pbrb-primary');
    await tap(at('.pbrb-subject').first());
    const fields = at('.pbrb-fields .pbrb-field');
    await click(fields.nth(0));
    await click(fields.nth(1));
    await at('.pbrb-table thead th').nth(1).waitFor();
    await click('.pbrb-bar .pbrb-add');
    const filter = at('.pbrb-editor select').first();
    await filter.selectOption('name');
    await filter.blur();
    await show(filter);
    assert.equal(await at('.pbrb-editor select').nth(1).inputValue(), 'contains');
    await fill('.pbrb-editor input', 'Lan');
    await click('.pbrb-editor .pbrb-primary');
    await at('.pbrb-total:not(.is-busy) b:text-is("1")').waitFor();
    await at('.pbrb-table tbody tr').filter({ hasText: 'Lan Nguyen' }).waitFor();
    await fill('.pbrb-name', title);
    const saved = await office.action(model, 'save_report', () => click('.pbrb-top .pbrb-primary'),
      ([name, spec, shared]) => name === title && spec.subject === 'people' && !shared);
    assert.ok(saved.id);
    await tap('.pbrb-top > .pbrb-iconbtn');
    const card = at('.pbrb-card__name').filter({ hasText: title });
    await show(card);
    await check('Saved private report retains the two fields and name filter', async () => {
      const copy = await office.call(model, 'open_report', [saved.id]);
      assert.deepEqual(copy.spec.columns, ['name', 'department']);
      const [f] = copy.spec.filters;
      return copy.ok && copy.report.name === title && !copy.report.shared &&
        f.key === 'name' && f.op === 'contains' && f.value === 'Lan' && await card.isVisible();
    });
  });
