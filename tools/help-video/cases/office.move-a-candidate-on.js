const assert = require('node:assert/strict');
const { guide, scene, words: w } = require('../hiring-story');

const meta = guide('move-a-candidate-on', 'applicants',
  w("Move a candidate to the next stage", "Chuyển ứng viên sang bước tiếp theo", "Lanjutkan kandidat ke tahap berikutnya"),
  w(["move a candidate on", "advance an applicant", "shortlist a candidate"], ["chuyển bước cho ứng viên", "chuyển ứng viên sang vòng sau"], ["lanjutkan kandidat", "pindahkan pelamar ke tahap berikutnya"]));

async function run(kit, { t }) {
  const { show, click, act, applicant, finishMove } = scene(kit);
  const person = await applicant('An Bui');
  assert.ok(person.can_move && person.active);
  await show('.pbhr-cd-sub', w('Check that An is still at the stage you just reviewed.',
    'Kiểm tra An vẫn ở bước vừa xem.', 'Pastikan An masih di tahap yang baru diperiksa.'),
  w('Move one stage', 'Chuyển một bước', 'Maju satu tahap'));
  await show('.pbhr-cd-acts button.primary', w('Use the main button to move forward one step.',
    'Dùng nút chính để chuyển sang bước kế tiếp.', 'Gunakan tombol utama untuk maju satu tahap.'));
  const result = await act('journey_stage', () => click('.pbhr-cd-acts button.primary',
    w('Choose @ when An is ready.', 'Khi An đã sẵn sàng, chọn @.', 'Jika An sudah siap, pilih @.')));
  await finishMove(person, result);
}
module.exports = { meta, run };
