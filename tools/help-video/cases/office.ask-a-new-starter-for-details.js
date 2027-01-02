const assert = require('node:assert/strict');
const { guide, scene, words: w, nextWeekday } = require('../people-story');

const meta = guide('ask-a-new-starter-for-details', 'joining', 'Joining > Invite someone', '.jnb-actions button.outline',
  w('Ask a new starter for their details', 'Mời người mới điền thông tin', 'Minta karyawan baru mengisi data'),
  w(['invite a new starter', 'request new starter details'], ['mời người mới', 'gửi lời mời nhận việc'],
    ['undang karyawan baru', 'minta data karyawan baru']));

async function run(kit, { t }) {
  const { at, click, enter, show, office } = scene(kit);
  const model = 'pb.joining.board', day = nextWeekday(1, 2), name = 'Linh Vu';
  const form = at('form.jnb-form.jnb-body');
  await click(meta.ready, w('In {ui:Joining}, choose @ for a starter hired outside the hiring board.',
    'Trong {ui:Gia nhập}, chọn @ cho người được tuyển ngoài hệ thống.',
    'Di {ui:Joining}, pilih @ untuk orang yang direkrut di luar sistem.'),
  w('Start an invitation', 'Tạo lời mời', 'Buat undangan'), { keyboard: true });
  await enter(form.locator('input').first(), name, w('Enter the full name as it should appear on the record.',
    'Nhập họ tên đầy đủ như trên hồ sơ.', 'Masukkan nama lengkap sesuai dokumen.'));
  await enter(form.locator('input[type=date]'), day, w('Choose the agreed first day. Linh starts on a Monday.',
    'Chọn ngày đi làm đã thống nhất. Linh bắt đầu vào thứ Hai.', 'Pilih hari pertama yang disepakati. Linh mulai hari Senin.'));
  const country = form.locator('select').first();
  await country.selectOption('VN');
  await show(country, w('Select the country of work. It determines which details Linh is asked for.',
    'Chọn quốc gia làm việc. Thông tin Linh cần điền tùy thuộc vào lựa chọn này.',
    'Pilih negara tempat bekerja. Data yang diminta dari Linh bergantung pada pilihan ini.'),
  w('Check the request', 'Kiểm tra lời mời', 'Periksa permintaan'));
  const job = t('Sales assistant', 'Trợ lý kinh doanh');
  await enter(form.locator('input').nth(2), job, w('Enter the job title. You can also choose a team and manager.',
    'Nhập chức danh. Bạn cũng có thể chọn nhóm và quản lý.', 'Masukkan jabatan. Anda juga bisa memilih tim dan atasan.'));
  const phone = '0000000101';
  await enter(form.locator('input[type=tel]'), phone, w('Add a contact number. We will pass on the link ourselves.',
    'Thêm số liên hệ. Ta sẽ tự gửi đường dẫn cho Linh.', 'Tambahkan nomor kontak. Kita akan menyampaikan tautannya sendiri.'));
  const language = form.locator('select').last(), lang = t('en_US', 'vi_VN');
  await language.selectOption(lang);
  await show(language, w('Choose the language Linh reads most easily.',
    'Chọn ngôn ngữ Linh dễ đọc nhất.', 'Pilih bahasa yang paling mudah dibaca Linh.'));
  const saved = await office.action(model, 'invite', () => click(form.locator('button.primary'),
    w('Choose @ once. This creates the request for Linh.', 'Chọn @ một lần để tạo yêu cầu cho Linh.',
      'Pilih @ sekali untuk membuat permintaan bagi Linh.'),
  w('Pass it on safely', 'Gửi an toàn', 'Bagikan dengan aman')), ([f]) => f.name === name && f.phone === phone && !f.email && f.lang === lang);
  assert.ok(saved.id && saved.mode === 'pass_on');
  await at('#jnb-title').filter({ hasText: name }).waitFor();
  await show('.jnb-strip [data-coach="joining-copy"]', w('No email was sent. Use {ui:Copy link} to send the private link directly to Linh.',
    'Chưa gửi email. Dùng {ui:Sao chép liên kết} để gửi riêng đường dẫn cho Linh.',
    'Email belum terkirim. Gunakan {ui:Copy link} untuk mengirim tautan pribadi ke Linh.'));
  await show('.jnb-strip [data-coach="joining-code"]', w('Use {ui:Show a code} and send it separately. Never put it in the same message as the link.',
    'Chọn {ui:Hiển thị mã} và gửi mã riêng. Không gửi mã và đường dẫn trong cùng một tin nhắn.',
    'Gunakan {ui:Show a code} dan kirim secara terpisah. Jangan kirim kode dan tautan dalam satu pesan.'));
  await kit.check('A single invitation is ready to share with no email or code shown', async () => {
    const invite = await office.call(model, 'get_one', [saved.id]);
    const matches = await office.call(model, 'get_page', [], { search: name });
    return matches.total === 1 && matches.rows[0].id === saved.id && invite.name === name && invite.state === 'invited'
      && invite.first_day === day && invite.job === job && invite.country_code === 'VN' && invite.can_link
      && invite.link.mode === 'pass_on' && !invite.link.sent_at && !invite.link.copied_at && !await at('.jnb-code').count();
  });
}
module.exports = { meta, run };
