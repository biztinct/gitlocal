const assert = require('node:assert/strict');
const { guide, scene, words: w } = require('../people-story');

const meta = guide('update-people-from-a-file', 'updates', 'Updates', '.pbu-hero .pbu-btn-lg',
  w('Update people from a spreadsheet and undo it', 'Cập nhật nhân viên từ bảng tính rồi hoàn tác',
    'Perbarui data karyawan dari spreadsheet dan batalkan'),
  w(['update employees from a spreadsheet', 'undo a bulk update'], ['cập nhật nhân viên từ excel', 'hoàn tác cập nhật hàng loạt'],
    ['perbarui data karyawan dari excel', 'batalkan pembaruan massal']));

async function run(kit, { t }) {
  const { at, show, tap, click, enter, office } = scene(kit);
  const model = 'pb.updates.desk', primary = '.pbu-fl-nav [data-flow-primary]:enabled';
  // The sticky action bar can sit well above the bottom of the panel.
  // Measure both bars after the sheet preview or a translated row settles.
  async function reveal(target) {
    const field = at(target);
    await office.settle(field);
    await field.evaluate(el => {
      const panel = el.closest('.pbu-fl-root');
      const top = Math.max(0, panel.querySelector('.pbu-fl-top').getBoundingClientRect().bottom);
      const bottom = Math.min(innerHeight, panel.querySelector('.pbu-fl-nav').getBoundingClientRect().top);
      const r = el.getBoundingClientRect();
      if (r.top < top + 10 || r.bottom > bottom - 10) {
        panel.scrollBy({ top: (r.top + r.bottom - top - bottom) / 2, behavior: 'instant' });
      }
    });
    return field;
  }
  const phones = () => office.call('hr.employee', 'search_read',
    [[['barcode', 'in', ['SUN031', 'SUN032']]], ['name', 'work_phone']], { order: 'barcode' });
  const before = await phones(), values = ['4101', '4102'];
  assert.deepEqual(before.map(p => p.name), ['Lan Nguyen', 'Mai Le']);
  const tile = at('.pbu-fl-tile').filter({ hasText: t('Change existing people', 'Cập nhật nhân viên hiện tại') });
  await tap(tile, w('In {ui:Updates}, choose existing people. We will change two work phone numbers.',
    'Trong {ui:Cập nhật}, chọn nhân viên hiện tại. Ta sẽ đổi hai số điện thoại công việc.',
    'Di {ui:Updates}, pilih karyawan yang sudah ada. Kita akan mengganti dua nomor telepon kantor.'),
  w('Choose a sheet', 'Chọn bảng tính', 'Pilih berkas'), { pointAt: tile.locator('.pbu-fl-ib') });
  const choose = await reveal('.pbu-fl-drop button.is-pri');
  const [chooser] = await Promise.all([kit.page.waitForEvent('filechooser'), click(choose,
    w('Choose @. Our sheet has one row per person, with a staff code and new number.',
      'Chọn @. Mỗi dòng có mã nhân viên và số mới của một người.',
      'Pilih @. Setiap baris berisi kode karyawan dan nomor baru.'), undefined, { keyboard: true })]);
  const file = { name: 'Phones.csv', mimeType: 'text/csv',
    buffer: Buffer.from('Sunrise ID,New phone\r\nSUN031,4101\r\nSUN032,4102\r\n') };
  const read = await office.action(model, 'read_columns', () => chooser.setFiles(file), (_, kw) => kw.filename === file.name);
  assert.ok(read.ok && read.rows === 2 && !read.from_sheet);
  await at('.pbu-fl-mrow').first().waitFor();
  async function match(header, target, line, chapter) {
    const field = at('.pbu-fl-mrow select[aria-label="' + header + '"]');
    if (!await field.count()) await at('.pbu-fl-fold').click();
    await field.selectOption(target);
    await at('.pbu-fl-mrow select[aria-label="' + header + '"]:has(option:checked[value="' + target + '"])').waitFor();
    await field.blur();
    await show(await reveal(field), line, chapter);
  }
  const phone = 'f:hr.employee:work_phone';
  await match('Sunrise ID', 'identity:code', w('Match the first column to the staff code so each row finds the right person.',
    'Ghép cột đầu với mã nhân viên để mỗi dòng tìm đúng người.',
    'Cocokkan kolom pertama dengan kode karyawan agar setiap baris menemukan orang yang tepat.'),
  w('Match and check', 'Ghép và kiểm tra', 'Cocokkan dan periksa'));
  await match('New phone', phone, w('Match the second column to work phone. Keep personal numbers separate.',
    'Ghép cột thứ hai với điện thoại công việc. Giữ riêng số cá nhân.',
    'Cocokkan kolom kedua dengan telepon kantor. Pisahkan nomor pribadi.'));
  const review = await office.action(model, 'review', () => click(primary,
    w('Choose @. You can still check everything before saving.',
      'Chọn @. Bạn vẫn có thể kiểm tra trước khi lưu.', 'Pilih @. Anda masih bisa memeriksa sebelum menyimpan.')),
  (_, kw) => kw.filename === file.name);
  assert.ok(review.ok && review.changes.length === 2);
  for (const [index, person] of before.entries()) {
    assert.ok(review.changes.some(c => c.emp_id === person.id && c.field_id === phone && c.value === values[index]));
    const row = at('.pbu-review tr').filter({ has: at('.pbu-who b').filter({ hasText: person.name }) });
    await row.locator('.pbu-now').filter({ hasText: values[index] }).waitFor();
  }
  const number = at('.pbu-review .pbu-now').filter({ hasText: '4102' });
  await show(await reveal(number), w('Compare both rows with the sheet. Mai’s number ends in two.',
    'Đối chiếu cả hai dòng với bảng tính. Số của Mai kết thúc bằng hai.',
    'Bandingkan kedua baris dengan berkas. Nomor Mai berakhir dengan angka dua.'));
  await click(primary, w('Choose @ to see what will happen.', 'Chọn @ để xem kết quả dự kiến.',
    'Pilih @ untuk melihat apa yang akan terjadi.'), w('Apply the update', 'Áp dụng cập nhật', 'Terapkan perubahan'));
  const name = t('Sales desk phones', 'Điện thoại phòng kinh doanh');
  await enter(await reveal('#pbu-name'), name, w('Give the update a name you can find in the history.',
    'Đặt tên dễ tìm trong lịch sử.', 'Beri nama yang mudah ditemukan di riwayat.'));
  await show(await reveal('#pbu-fl-outcomes'), w('Check whether approval is needed. Here both numbers will change now.',
    'Xem có cần duyệt không. Ở đây cả hai số sẽ đổi ngay.', 'Periksa apakah perlu persetujuan. Di sini kedua nomor langsung berubah.'));
  const saved = await office.action(model, 'apply', () => click(primary,
    w('Choose @ once. Wait for the result.', 'Chọn @ một lần rồi chờ kết quả.', 'Pilih @ sekali lalu tunggu hasilnya.')),
  (_, kw) => kw.name === name && kw.changes.length === 2);
  assert.ok(saved.ok && saved.batch_id && saved.written === 2 && !saved.pending);
  assert.deepEqual((await phones()).map(p => p.work_phone), values);
  await click('.pbu-fl-done .pbu-row button.is-ghost', w('If you used the wrong sheet, choose @ to review the reversal.',
    'Nếu dùng nhầm bảng tính, chọn @ để xem cách hoàn tác.', 'Jika berkasnya keliru, pilih @ untuk meninjau pembatalan.'),
  w('Undo a mistake', 'Hoàn tác khi có sai sót', 'Batalkan jika keliru'));
  const undo = await office.action(model, 'undo', () => click('.modal-dialog .modal-footer button.btn-primary',
    w('Check the update name and choose @. Later edits are kept.',
      'Kiểm tra tên và chọn @. Các sửa đổi sau đó vẫn được giữ.', 'Periksa nama lalu pilih @. Suntingan setelahnya tetap tersimpan.')),
  (_, kw) => kw.batch_id === saved.batch_id);
  assert.ok(undo.ok && undo.restored === 2 && !undo.skipped_changed_since);
  await show(at('.pbu-hrow').filter({ hasText: name }).locator(':scope > .pbu-chip'),
    w('Find the update in history and check that it was undone.',
      'Tìm trong lịch sử và kiểm tra cập nhật đã được hoàn tác.', 'Cari di riwayat dan pastikan perubahan sudah dibatalkan.'));
  await kit.check('Both original numbers restored and the named update undone', async () => {
    // An empty phone comes back as '' after undo and false before: the same to a user.
    const plain = rows => rows.map(p => ({ ...p, work_phone: p.work_phone || '' }));
    assert.deepEqual(plain(await phones()), plain(before), 'Expected both original numbers after undo');
    const history = await office.call(model, 'get_history', []);
    return history.batches.some(b => b.id === saved.batch_id && b.name === name && b.state === 'undone');
  });
}
module.exports = { meta, run };

