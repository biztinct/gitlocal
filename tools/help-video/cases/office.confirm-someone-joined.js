const assert = require('node:assert/strict');
const { guide, scene, words: w } = require('../hiring-story');

const meta = guide('confirm-someone-joined', 'offers',
  w("Confirm someone has joined", "Xác nhận ứng viên đã đi làm", "Konfirmasi kandidat sudah mulai bekerja"),
  w(["confirm a candidate joined", "confirm they joined", "someone started today"], ["xác nhận đã vào làm", "xác nhận ứng viên đã nhận việc"], ["konfirmasi sudah bergabung", "pastikan kandidat sudah masuk kerja"]));

async function run(kit, { t }) {
  const { at, show, click, act, candidate, read } = scene(kit);
  const today = require('./common').isoDate(), row = at(meta.ready);
  const name = row.locator('.pbhr-p9-who-tx b');
  await show(name, w('In Offers, find Ha Vo on the agreed first day.', 'Trong mục thư mời, tìm Ha Vo vào ngày hẹn đi làm.',
    'Di daftar tawaran, cari Ha Vo pada hari pertama kerja.'),
  w('Find the signed offer', 'Tìm thư đã ký', 'Cari tawaran yang ditandatangani'));
  await show(row.locator('.pbhr-p9-rolechip'), w('Check the job against the signed offer.',
    'Đối chiếu vị trí với thư đã ký.', 'Cocokkan posisi dengan tawaran yang ditandatangani.'));
  await show(row.locator('.pbhr-p9-pill').first(), w('A signature alone does not confirm attendance.',
    'Có chữ ký chưa có nghĩa là đã đi làm.', 'Tanda tangan saja belum membuktikan kehadiran.'));
  const person = await candidate(name, 'Ha Vo', w('Open Ha’s record once you know Ha has arrived.',
    'Mở hồ sơ khi biết Ha đã đến.', 'Buka data Ha setelah memastikan Ha sudah datang.'));
  const planned = person.joining;
  assert.ok(planned.can_act && planned.state === 'signed' && planned.expected === today && !planned.employee_id);
  const date = at('.pbhr-p6-hero-tx b');
  await show(date.filter({ hasText: planned.expected_long }), w('Compare the planned day with the actual first day.',
    'So sánh ngày dự kiến và ngày thực tế.', 'Bandingkan tanggal rencana dengan hari pertama sebenarnya.'),
  w('Confirm the date', 'Xác nhận ngày', 'Konfirmasi tanggal'));
  await click(at('.pbhr-p6-hero-acts button').first(), w('Choose @.', 'Chọn @.', 'Pilih @.'));
  const form = at('.pbhr-p6-dialog'), actual = form.locator('input[type=date]');
  assert.equal(await actual.inputValue(), today);
  await show(actual, w('Use the day Ha actually started. In this example it is today.',
    'Nhập ngày Ha đi làm thực tế. Ví dụ này là hôm nay.', 'Gunakan hari Ha mulai bekerja. Di sini tanggalnya hari ini.'));
  await show(form.locator('.pbhr-drawer-sub'), w('This creates an employee record. You cannot undo it here.',
    'Thao tác tạo hồ sơ nhân viên và không thể hoàn tác tại đây.', 'Data karyawan akan dibuat dan tidak bisa dibatalkan di sini.'),
  w('Check the new record', 'Kiểm tra hồ sơ mới', 'Periksa data baru'));
  const result = await act('confirm_joined', () => click(form.locator('.pbim-modal__foot button.primary'),
    w('If the date is right, choose @.', 'Nếu đúng ngày, chọn @.', 'Jika tanggalnya benar, pilih @.'), undefined, { captionTop: true }));
  await form.waitFor({ state: 'hidden' });
  const saved = (await read('get_candidate', person.id)).joining;
  assert.equal(saved.state, 'joined');
  await show(date.filter({ hasText: saved.joined_words }), w('Ha’s record now shows the confirmed first day.',
    'Hồ sơ Ha đã hiện ngày đi làm được xác nhận.', 'Data Ha kini menunjukkan tanggal mulai yang dikonfirmasi.'));
  await kit.check('The same signed offer now has an employee and start date', async () =>
    saved.offer_id === planned.offer_id && saved.joined_on === today && !!result.employee_id &&
    saved.employee_id === result.employee_id && saved.case_id === result.case_id);
}
module.exports = { meta, run };
