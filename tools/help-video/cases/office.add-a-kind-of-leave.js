const { assert, guide, scene, w } = require('../leave-story');

const meta = guide('add-a-kind-of-leave', 'setup',
  w("Add a kind of leave", "Thêm loại nghỉ phép", "Tambah jenis cuti"),
  w(["add a new kind of leave", "create a leave type", "new leave category"],
    ["thêm loại nghỉ phép", "tạo loại nghỉ mới", "thêm loại phép mới"],
    ["tambah jenis cuti", "buat jenis cuti baru", "tambahkan kategori cuti"]));

async function run(kit) {
  const { at, show, click, fill, office } = scene(kit);
  await click(meta.ready, w('In Leave set-up, choose @.', 'Trong Thiết lập nghỉ phép, chọn @.',
    'Di pengaturan cuti, pilih @.'), w('Name the leave', 'Đặt tên loại nghỉ', 'Beri nama cuti'));
  const fields = at('.pblk-drawer input[maxlength="80"]');
  await fill(fields.first(), 'Study leave', w('Give the new kind a short English name.',
    'Nhập tên ngắn bằng tiếng Anh.', 'Isi nama singkat dalam bahasa Inggris.'));
  await fill(fields.nth(1), 'Nghỉ học tập', w('Add the Vietnamese name for people who use it.',
    'Thêm tên tiếng Việt cho người dùng.', 'Tambahkan nama dalam bahasa Vietnam.'));
  await fill(fields.nth(2), 'Cuti belajar', w('Add the Indonesian name here.',
    'Thêm tên tiếng Indonesia ở đây.', 'Isi nama dalam bahasa Indonesia di sini.'));
  const section = at('.pblk-dr-body .pblk-sec').first();
  const country = section.locator('select:has(option[value="VN"])');
  await country.selectOption('VN');
  assert.equal(await country.inputValue(), 'VN');
  await show(country, w('Limit this example to people working in Vietnam.',
    'Ví dụ này chỉ cho người làm việc ở Việt Nam.', 'Contoh ini hanya untuk staf di Vietnam.'),
  w('Check the rules', 'Kiểm tra quy định', 'Periksa aturan'));
  await show(at('.pblk-drawer .pbim-segbtn.on').first(), w('Check how people can take this leave. Here we use days.',
    'Kiểm tra đơn vị nghỉ. Ví dụ này tính theo ngày.', 'Periksa satuannya. Contoh ini memakai hari.'));
  await show('.pblk-field:has(.pblk-link) select', w('Check who will review each request.',
    'Kiểm tra ai sẽ duyệt từng đơn.', 'Periksa siapa yang akan meninjau pengajuan.'));
  await show(at('.pblk-drawer .pbim-segbtn.on').nth(1), w('Check whether the days will be paid.',
    'Kiểm tra ngày nghỉ có hưởng lương hay không.', 'Periksa apakah cuti dibayar.'),
  w('Save it switched off', 'Lưu và để tắt', 'Simpan tanpa mengaktifkan'));
  const kind = await office.action('pb.leave.setup', 'save_kind', () => click('.pblk-dr-foot button:nth-last-child(2)',
    w('Choose @ while you check the allowance.', 'Chọn @ trong khi kiểm tra số ngày được cấp.',
      'Pilih @ sambil memeriksa jatah cuti.'), undefined, { captionTop: true }));
  assert.ok(kind.id && kind.state !== 'on');
  await at('.pblk-dr-head h2:text-is("Study leave")').waitFor();
  await show('.pblk-dr-tools .pblk-badge:not(.is-on)', w('It is saved. Staff cannot request it until you switch it on.',
    'Đã lưu. Nhân viên chỉ có thể xin nghỉ sau khi bạn bật.', 'Tersimpan. Staf baru bisa mengajukan setelah diaktifkan.'));
  await kit.check('All three names are saved for Vietnam and the new kind is still off', async () => {
    const saved = await office.call('pb.leave.setup', 'get_kind', [kind.id]);
    return saved.names.en === 'Study leave' && saved.names.vi === 'Nghỉ học tập' && saved.names.id === 'Cuti belajar' &&
      saved.state !== 'on' && saved.unit === 'day' && saved.country === 'VN';
  });
}

module.exports = { meta, run };
