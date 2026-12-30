const assert = require('node:assert/strict');
const { guide, scene, words: w } = require('../hiring-story');

const meta = guide('add-a-candidate', 'roles',
  w("Add a candidate to a role", "Thêm ứng viên vào vị trí", "Tambahkan kandidat ke posisi"),
  w(["add a candidate", "add an applicant"], ["thêm ứng viên", "nhập hồ sơ ứng viên"], ["tambah kandidat", "masukkan pelamar"]));

async function run(kit, { t }) {
  const { at, show, enter, click, role, candidate, read } = scene(kit);
  const job = await role();
  await show('.pbhr-role-h1', w('Check the job and location before adding a name.',
    'Kiểm tra công việc và địa điểm trước khi thêm người.', 'Periksa posisi dan lokasi sebelum menambahkan nama.'), undefined, { text: true });
  await click(at('.pbhr-role-acts button').filter({ hasText: t('Add a candidate', 'Thêm ứng viên', 'Tambah kandidat') }),
    w('Choose @ on this role.', 'Chọn @ cho vị trí này.', 'Pilih @ di posisi ini.'));
  const form = at('.modal-dialog:has(.o_field_widget[name=partner_name])');
  const input = name => form.locator('.o_field_widget[name=' + name + '] input');
  const name = 'Vy Dao', email = 'vy@sunrise.example';
  await enter(input('partner_name'), name, w('Use the full name on the application.',
    'Nhập họ tên như trên hồ sơ.', 'Masukkan nama lengkap sesuai lamaran.'),
  w('Add contact details', 'Thêm thông tin liên hệ', 'Tambahkan kontak'));
  await enter(input('email_from'), email, w('Enter an address the candidate checks regularly.',
    'Nhập địa chỉ email ứng viên thường dùng.', 'Masukkan alamat email yang sering diperiksa kandidat.'));
  await enter(input('partner_phone'), '0000000000', w('Add a contact number. This example uses a practice number.',
    'Thêm số liên hệ. Đây là số dùng để thực hành.', 'Tambahkan nomor kontak. Contoh ini memakai nomor latihan.'));
  await show(form.locator('.o_field_widget[name=job_id]').filter({ hasText: job.title }),
    w('The job is already filled in from the board.', 'Vị trí đã được điền sẵn từ bảng.', 'Posisi sudah terisi dari papan.'));
  await click(form.locator('.modal-footer button.btn-primary'),
    w('Check the spelling, then choose @.', 'Kiểm tra chính tả rồi chọn @.', 'Periksa ejaan lalu pilih @.'), undefined, { captionTop: true });
  const person = await candidate(at('.pbhr-kc-nm').filter({ hasText: name }), name,
    w('Open Vy Dao’s new card on this board.', 'Mở thẻ mới của Vy Dao trên bảng.', 'Buka kartu baru Vy Dao di papan ini.'),
    w('Check the saved details', 'Kiểm tra thông tin đã lưu', 'Periksa data tersimpan'));
  await show(at('.pbhr-cd-kv b').filter({ hasText: email }), w('Check the saved email against the application.',
    'Đối chiếu email đã lưu với hồ sơ.', 'Cocokkan email yang tersimpan dengan lamaran.'));
  await kit.check('Saved on this role with both contact details', async () => {
    const saved = await read('get_candidate', person.id);
    return saved.name === name && saved.requisition_id === job.id && saved.email === email &&
      saved.phone.replace(/\D/g, '') === '0000000000';
  });
}
module.exports = { meta, run };
