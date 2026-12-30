const assert = require('node:assert/strict');
const { guide, scene, words: w } = require('../hiring-story');

const meta = guide('turn-a-candidate-down', 'applicants',
  w("Turn a candidate down kindly", "Từ chối ứng viên một cách lịch sự", "Tolak kandidat dengan sopan"),
  w(["turn down an applicant", "reject a candidate", "decline a candidate"], ["từ chối ứng viên", "loại hồ sơ ứng viên"], ["tolak kandidat", "tolak pelamar"]));

async function run(kit, { t }) {
  const { at, show, click, enter, act, applicant, finishMove } = scene(kit);
  const person = await applicant('An Bui');
  assert.ok(person.can_move);
  await click('.pbhr-cd-acts .pbhr-no', w('Choose @ to review the possible outcomes.',
    'Chọn @ để xem các kết quả có thể chọn.', 'Pilih @ untuk meninjau pilihan hasil.'),
  w('Record a fair reason', 'Ghi lý do rõ ràng', 'Catat alasan yang adil'), { captionTop: true });
  const form = at('.pbhr-dialog:has(.pbhr-outcomes)');
  await show(form.locator('.pbhr-outcome.on b'), w('Check the selected outcome fits a decision at screening.',
    'Kiểm tra kết quả đã chọn phù hợp với vòng lọc hồ sơ.', 'Pastikan hasil yang dipilih sesuai untuk tahap seleksi awal.'));
  const reason = t('This role needs more retail experience.', 'Vị trí này cần thêm kinh nghiệm bán lẻ.',
    'Posisi ini membutuhkan lebih banyak pengalaman ritel.');
  await enter(form.locator('textarea'), reason, w('Keep the reason short and focus on the job requirements.',
    'Ghi ngắn gọn, tập trung vào yêu cầu công việc.', 'Tulis alasan singkat berdasarkan kebutuhan pekerjaan.'));
  const mail = form.locator('input[type=checkbox]');
  assert.equal(await mail.isChecked(), false);
  await show(mail, w('Leave email off if you plan to call An and thank them personally.',
    'Bỏ trống ô email nếu bạn sẽ gọi cảm ơn An.', 'Jangan centang email jika Anda akan menelepon An untuk berterima kasih.'),
  undefined, { captionTop: true });
  const result = await act('journey_stage', () => click(form.locator('.pbim-modal__foot button.primary'),
    w('Choose @ to save the decision.', 'Chọn @ để lưu quyết định.', 'Pilih @ untuk menyimpan keputusan.'),
    undefined, { captionTop: true }));
  await finishMove(person, result, reason);
}
module.exports = { meta, run };
