const { assert, guide, scene, w } = require('../setup-story');

const meta = guide('change-a-sign-in',
  'biz_access.action_pb_access_board', '.pbva-studio-scope select',
  w('Change someone’s sign-in email', 'Đổi email đăng nhập của nhân viên', 'Ubah email masuk karyawan'),
  w(['change a sign-in', 'change a colleague’s sign-in email', 'update an employee’s sign-in'],
    ['đổi tên đăng nhập cho nhân viên', 'đổi email đăng nhập cho đồng nghiệp', 'sửa thông tin đăng nhập của nhân viên'],
    ['ubah email masuk rekan kerja', 'ganti alamat masuk karyawan', 'ubah nama pengguna karyawan']));

async function run(kit) {
  const { at, office, person, show, press, fill, proof, lang } = scene(kit);
  await person();
  const button = (en, vi) => at('.pbva-desk-acts').getByRole('button', { name: lang === 'vi' ? vi : en, exact: true });
  await show(button('Email a set-password link', 'Gửi liên kết đặt mật khẩu'), w(
    'This sends a password link. Leave it alone for an email change.',
    'Nút này gửi liên kết đặt mật khẩu. Đổi email thì bỏ qua.', 'Tombol ini mengirim tautan sandi. Lewati untuk mengganti email.'));
  await press(button('Change sign-in', 'Đổi tên đăng nhập'), w('Change the address', 'Đổi địa chỉ', 'Ganti alamat'));
  const address = 'vy.ho@sunrise.example';
  await fill('#pbva-new-login', address, w('Enter the new address. Check each letter.',
    'Nhập địa chỉ mới. Kiểm tra từng chữ.', 'Masukkan alamat baru. Periksa ejaannya.'));
  assert.ok(await at('.pbva-modal .pbva-check input').isChecked());
  await show('.pbva-modal .pbva-check', w('Keep this tick to change the contact email too.',
    'Giữ dấu tích để đổi cả email liên hệ.', 'Biarkan tercentang untuk mengganti email kontak juga.'));
  await show('.pbva-modal-b .pbva-hint', w('Vy will sign in again with the same password.',
    'Vy sẽ đăng nhập lại bằng mật khẩu cũ.', 'Vy akan masuk lagi dengan kata sandi yang sama.'));
  const saved = await office.action('pb.access', 'change_sign_in', () => press('.pbva-modal-f .primary', proof),
    ([, value, both]) => value === address && both);
  assert.ok(saved.ok);
  // Access Studio reloads the open record immediately. Its list is
  // fetched separately when the search changes.
  await fill('.pbva-plist-search input', address, w('Search for the new address to check the change.',
    'Tìm địa chỉ mới để kiểm tra thay đổi.', 'Cari alamat baru untuk memeriksa perubahan.'));
  await at('.pbva-personrow.is-on small').filter({ hasText: address }).waitFor();
  const updated = at('.pbva-pass-sub span:first-child').filter({ hasText: address });
  await show(updated, w('Vy’s record now shows the new sign-in.', 'Hồ sơ của Vy đã hiện tên đăng nhập mới.', 'Data Vy kini menampilkan alamat masuk baru.'));
  await kit.check('New sign-in on the same person', async () =>
    (await at('.pbva-pass-id h3').innerText()).trim() === 'Vy Ho' && (await updated.innerText()).trim() === address);
}
module.exports = { meta, run };
