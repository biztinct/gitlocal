const assert = require('node:assert/strict');
const { timeGuide, scene, words, nextWeekday } = require('../time-story');

const meta = timeGuide('make-a-shift-pattern', 'patterns', 'Patterns',
  '.pbsp-head-actions button.primary', words('Make a repeating shift pattern',
    'Tạo lịch xoay ca lặp lại', 'Buat pola sif berulang'),
  words(['make a shift pattern', 'repeat shifts'],
    ['tạo lịch xoay ca', 'tạo mẫu ca lặp lại'],
    ['buat pola sif', 'jadwal sif berulang']));

async function run(kit, { t }) {
  const { at, office, show, click, tap, enter } = scene(kit);
  const name = t('Sales weekdays', 'Ca ngày thường của đội kinh doanh');
  const model = 'pb.shift.patterns';
  if (kit.lang === 'vi') {
    const label = at('.pbms-rail [aria-current="page"] .pbms-rail__l');
    assert.equal((await label.textContent()).trim(), 'Xoay ca');
    await kit.check('The entire selected menu label is visible above Settings', () => label.evaluate(el => {
      const r = el.getBoundingClientRect();
      return [r.top + 1, r.bottom - 1].every(y => el.contains(document.elementFromPoint(r.left + r.width / 2, y)));
    }));
  }
  await click(meta.ready, words('In Patterns, choose @.', 'Trong Xoay ca, chọn @.', 'Di Patterns, pilih @.'),
    words('Set the cycle', 'Đặt chu kỳ', 'Atur siklus'), { keyboard: true });
  await enter('.pbsp-field > input[type=text]', name, words('Give this pattern a name the team will recognise.',
    'Đặt tên dễ nhớ cho lịch của nhóm.', 'Beri pola ini nama yang mudah dikenali tim.'));
  const start = nextWeekday(1);
  await enter('.pbsp-field input[type=date]', start, words('Start the cycle next Monday.', 'Bắt đầu chu kỳ vào thứ Hai tới.',
    'Mulai siklus pada Senin depan.'));
  await tap(at('.pbsp-chip').first(), words('Choose one week so the same seven days repeat.',
    'Chọn một tuần để lặp lại bảy ngày này.', 'Pilih satu minggu agar tujuh hari ini berulang.'));
  assert.equal(await at('.pbsp-day').count(), 7);
  const shift = at('.pbsp-brush:has(b:text-is("HV"))');
  await tap(shift, words('Pick the Sales shift, from eight to five.', 'Chọn ca Kinh doanh từ tám giờ đến năm giờ.',
    'Pilih sif Sales dari pukul delapan sampai lima.'), words('Fill the workdays', 'Xếp ngày làm việc', 'Isi hari kerja'));
  await click(at('.pbsp-brush-tools button').first(), words('Choose @ to fill five days at once.',
    'Chọn @ để xếp năm ngày cùng lúc.', 'Pilih @ untuk mengisi lima hari sekaligus.'));
  assert.equal(await at('.pbsp-day.is-off').count(), 2);
  await show(at('.pbsp-week').first(), words('Check the five shifts. Saturday and Sunday stay free.',
    'Kiểm tra năm ca. Thứ Bảy và Chủ nhật được nghỉ.', 'Periksa lima sif. Sabtu dan Minggu tetap libur.'));
  await enter('.pbsp-dr input[type=search]', 'Mai Le', words('Find Mai Le to add her to the first team.',
    'Tìm Mai Le để thêm vào nhóm đầu tiên.', 'Cari Mai Le untuk memasukkannya ke tim pertama.'),
  words('Add a person and save', 'Thêm người và lưu', 'Tambahkan orang dan simpan'));
  await tap(at('.pbsp-found-b').filter({ hasText: 'Mai Le' }), words('Select Mai and check her team.',
    'Chọn Mai và kiểm tra nhóm của Mai.', 'Pilih Mai dan periksa timnya.'));
  await at('.pbsp-mb').filter({ hasText: 'Mai Le' }).waitFor();
  const saved = await office.action(model, 'save_pattern', () => click('.pbsp-dr-foot button.primary',
    words('Choose @ to keep the pattern.', 'Chọn @ để lưu lịch.', 'Pilih @ untuk menyimpan pola.')));
  await show(at('.pbsp-card-id').filter({ hasText: name }), words('The pattern is saved. Making and publishing shifts are separate steps.',
    'Đã lưu lịch xoay ca. Bạn có thể tạo và công khai ca sau.', 'Pola tersimpan. Pembuatan dan penerbitan sif dilakukan terpisah.'));
  await kit.check('One weekly pattern for Mai, with no shifts created', async () => {
    const p = await office.call(model, 'get_pattern', [saved.id]);
    assert.deepEqual([p.name, p.start_date, p.cycle_days, p.drafts, p.published], [name, start, 7, 0, 0]);
    assert.deepEqual(p.members.map(m => m.name), ['Mai Le']);
    assert.deepEqual(p.slots.map(s => s.day).sort(), [0, 1, 2, 3, 4]);
    return new Set(p.slots.map(s => s.template_id)).size === 1 && p.slots.every(s => !!s.template_id);
  });
}
module.exports = { meta, run };
