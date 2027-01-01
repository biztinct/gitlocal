const { assert, guide, scene, w } = require('../setup-story');

const meta = guide('give-someone-access',
  'biz_access.action_pb_access_board', '.pbva-studio-scope select',
  w('Give someone a role', 'Cấp vai trò cho người khác', 'Beri seseorang peran'),
  w(['give someone access', 'assign a role to a colleague', 'give a staff member a role'],
    ['cấp quyền cho nhân viên', 'gán vai trò cho đồng nghiệp', 'thêm vai trò cho nhân viên'],
    ['beri akses kepada karyawan', 'tetapkan peran untuk rekan kerja', 'tambahkan peran untuk staf']));

async function run(kit) {
  const { at, office, person, attendance, press, tap, fill, show, waiting, dismissReceipt, proof, name } = scene(kit);
  const role = await attendance();
  await person(true);
  const give = at('.pbva-pass-actions').getByRole('button', {
    name: office.lang === 'vi' ? 'Giao vai trò' : 'Give a role', exact: true,
  });
  await press(give, w('Choose one role', 'Chọn một vai trò', 'Pilih satu peran'));
  const option = at('.pbva-pickable').filter({ has: at('b:text-is(' + JSON.stringify(role.name) + ')') });
  await tap(option, w('Choose the team role for checking clock times.',
    'Chọn vai trò của nhóm kiểm tra giờ chấm công.', 'Pilih peran tim pemeriksa jam absensi.'));
  await show('.pbva-pickable.is-on', w('Read what this allows. Select only what Vy needs.',
    'Đọc các quyền được cấp. Chỉ chọn quyền Vy cần.', 'Baca hak aksesnya. Pilih hanya yang Vy perlukan.'));
  const reason = w('Check clock times for Sales', 'Kiểm tra giờ công của nhóm bán hàng', 'Periksa jam kerja tim penjualan')[office.lang];
  await fill('.pbva-modal textarea', reason, w('Explain why. This stays in the history.',
    'Ghi lý do. Nội dung này được lưu trong lịch sử.', 'Tulis alasannya. Ini tersimpan di riwayat.'));
  const result = await office.action('pb.access', 'grant_many', () => press('.pbva-modal-f .primary', proof),
    ([ids,, note]) => ids.length === 1 && ids[0] === role.id && note === reason);
  assert.ok(result.ok);
  if (result.pending) return waiting(result, role, 'grant', reason);
  await dismissReceipt();
  await show('.pbva-pass-id h3', w('Check Vy’s name again after saving.', 'Sau khi lưu, kiểm tra lại tên Vy.', 'Periksa lagi nama Vy setelah menyimpan.'));
  const assigned = name('.pbva-passrole-tx', role.name);
  await show(assigned, w('The role now appears on Vy’s record.', 'Vai trò đã có trong hồ sơ của Vy.', 'Peran kini tercantum di data Vy.'));
  await kit.check('Vy holds the one selected role', async () =>
    await assigned.count() === 1 && await at('.pbva-personrow.is-on').innerText().then(t => t.includes('Vy Ho')));
}
module.exports = { meta, run };
