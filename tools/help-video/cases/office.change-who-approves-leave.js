const { assert, guide, scene, w } = require('../leave-story');

const meta = guide('change-who-approves-leave', 'setup',
  w("Change who approves leave", "Đổi người duyệt nghỉ phép", "Ubah penyetuju cuti"),
  w(["change who approves leave", "change the leave approver", "set the leave approval path"],
    ["đổi người duyệt nghỉ phép", "thay đổi luồng duyệt nghỉ phép", "đổi người duyệt đơn nghỉ"],
    ["ubah penyetuju cuti", "ganti alur persetujuan cuti", "atur siapa yang menyetujui cuti"]));

async function run(kit) {
  const { at, annual, show, office, tap } = scene(kit);
  const board = await office.call('pb.leave.setup', 'get_board', []);
  const wholeDays = board.options.units.find(u => u.key === 'day').label;
  // Other kinds can include the same words. Keep every cell on one
  // strictly matched row, even after the current path changes.
  const company = 'DEMO Sunrise Trading';
  const row = at('.pblk-row')
    .filter({ has: at(`.pblk-kind > b:text-is("${annual}")`) })
    .filter({ has: at('.pblk-kind > small').filter({ hasText: company }) })
    .filter({ has: at(`td:nth-child(3):text-is(${JSON.stringify(wholeDays)})`) });
  await row.waitFor({ state: 'visible' });
  const name = row.locator('td:first-child');
  const select = row.locator('.pblk-path .pblk-pathsel:visible');
  const path = key => board.paths.find(p => p.ready_key === key);
  await show(name, w('In Leave set-up, find annual leave.',
    'Trong Thiết lập nghỉ phép, tìm nghỉ phép năm.', 'Di pengaturan cuti, cari cuti tahunan.'),
  w('Check the scope', 'Kiểm tra phạm vi', 'Periksa cakupan'));
  await show(row.locator('td:nth-child(2)'), w('Check the country. This change applies to the whole kind of leave.',
    'Kiểm tra quốc gia. Thay đổi áp dụng cho cả loại nghỉ.', 'Periksa negara. Perubahan berlaku untuk jenis cuti ini.'));
  await show(row.locator('td:last-child'), w('Check the status so you know if people can request it.',
    'Xem trạng thái để biết nhân viên có thể xin nghỉ chưa.', 'Periksa status agar tahu apakah cuti bisa diajukan.'));
  assert.equal(await select.inputValue(), String(path('manager').id));
  await show(select, w('Only the manager reviews these requests at present.',
    'Hiện chỉ quản lý duyệt các đơn này.', 'Saat ini hanya manajer yang meninjau pengajuan ini.'),
  w('Choose the reviewers', 'Chọn người duyệt', 'Pilih penyetuju'));
  const next = path('both');
  assert.equal(next.steps.length, 2);
  await show(select, w('Check the agreed order first. This choice saves immediately.',
    'Kiểm tra thứ tự trước. Lựa chọn này được lưu ngay.', 'Periksa urutannya dahulu. Pilihan langsung disimpan.'));
  const reply = await office.action('pb.leave.setup', 'set_kind_path',
    () => select.selectOption(String(next.id)), args => args[1] === next.id);
  assert.equal(reply.main_path_id, next.id);
  await show(select, w('Choose {ui:' + next.name + '} to add a second check.',
    'Chọn {ui:' + next.name + '} để thêm bước duyệt.', 'Pilih {ui:' + next.name + '} untuk pemeriksaan kedua.'));
  const saved = await office.call('pb.leave.setup', 'get_kind', [reply.kind_id]);
  assert.deepEqual([saved.name, saved.company, saved.unit, saved.path_id], [annual, company, 'day', next.id]);
  // The right-hand columns have scrolled the name out of the table frame.
  // Restore it before measuring the outline and planning the pointer route.
  await name.scrollIntoViewIfNeeded();
  await tap(name, w('Open the kind again to check what was saved.',
    'Mở loại nghỉ để kiểm tra lựa chọn đã lưu.', 'Buka jenis cuti untuk memeriksa hasilnya.'),
  w('Check the saved order', 'Kiểm tra thứ tự đã lưu', 'Periksa urutan tersimpan'), { keyboard: false });
  const savedPath = at('.pblk-field:has(.pblk-link) select');
  assert.equal(await savedPath.inputValue(), String(next.id));
  await show('.pblk-dr-head h2:text-is("Annual leave")', w('This is the saved route for annual leave. Check other kinds separately.',
    'Đã lưu luồng cho phép năm. Hãy kiểm tra riêng các loại khác.', 'Alur cuti tahunan tersimpan. Periksa jenis lain secara terpisah.'));
  await show(savedPath, w('The manager comes first. HR checks the request next.',
    'Quản lý duyệt trước. Sau đó nhân sự kiểm tra đơn.', 'Manajer lebih dahulu, lalu HR memeriksa pengajuan.'));
  await kit.check('The reopened kind shows the saved two-step approval path', async () => {
    const label = await savedPath.locator('option:checked').innerText();
    return saved.path_id === next.id && label.includes(next.name) && label.includes(next.steps.join(' → '));
  });
}

module.exports = { meta, run };
