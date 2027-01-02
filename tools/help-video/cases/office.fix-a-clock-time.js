const assert = require('node:assert/strict');
const { story, workforce, cues, words } = require('../office-story');
const { nextWeekday } = require('./common');

const meta = story('fix-a-clock-time', workforce('time', 'Time > Exceptions', '[data-coach="wf-time"]'),
  words('Fix a missing clock-out for someone', 'Sửa giờ ra bị thiếu cho nhân viên', 'Perbaiki jam pulang karyawan yang hilang'),
  words(['fix an employee clock time', 'correct a missing clock-out'], ['sửa giờ ra cho nhân viên', 'sửa giờ chấm công bị thiếu'],
    ['perbaiki jam absen karyawan', 'koreksi jam pulang yang hilang']));

async function run(kit, { t }) {
  const { page, office } = kit;
  const { say, click } = cues(kit);
  const tab = page.locator('[data-coach="wf-time"] [role=tab]').filter({ hasText: t('Exceptions', 'Ngoại lệ') });
  await kit.step(words('In Time, click {ui:Exceptions} to find missing clock times.',
    'Trong Chấm công, bấm {ui:Ngoại lệ} để tìm giờ chấm công bị thiếu.',
    'Di Time, klik {ui:Exceptions} untuk mencari jam yang hilang.'),
  { chapter: words('Find the day', 'Tìm ngày cần sửa', 'Cari tanggal') });
  await kit.tap(tab);
  const back = page.locator('.pbtimehub-ctx .wfctx-week button.wfctx-nav:has(.wfctx-flip)');
  const start = nextWeekday(1, -1), day = nextWeekday(5, -1);
  await kit.step(words('Go back one week. Minh forgot to clock out on Friday.',
    'Quay lại tuần trước. Minh quên chấm công ra hôm thứ Sáu.', 'Mundur satu minggu. Minh lupa absen pulang hari Jumat.'));
  const end = nextWeekday(7, -1);
  // Opening Exceptions also loads this method. Ignore that first week's reply.
  const week = await office.action('pb.attendance.flow', 'get_control_data', () => kit.tap(back),
    ([from, to]) => from === start && to === end);
  assert.deepEqual(week.window, { from: start, to: end });
  const missing = week.exceptions.filter(x => x.name === 'Minh Tran' && x.kind === 'missing_checkout');
  assert.equal(missing.length, 1, 'Expected one missing clock-out for Minh in the selected week');
  const [x] = missing;
  assert.deepEqual([x.date, x.known_in_min, x.shift_end_min, x.can_fix_now], [day, 780, 1020, true]);
  const row = page.locator('[data-coach="wf-exceptions"] .xr:has(.wf-tbox.is-locked)').filter({ hasText: 'Minh Tran' });
  await office.settle(row);
  await say(row.locator('.xr-who'), words('Find Minh Tran in the list.', 'Tìm Minh Tran trong danh sách.', 'Cari Minh Tran di daftar.'));
  await say(row.locator('.xr-day'), words('Check the day and the planned shift.', 'Kiểm tra ngày và ca làm việc.',
    'Periksa tanggal dan jadwal sif.'), words('Check the times', 'Kiểm tra giờ', 'Periksa jam'));
  await say(row.locator('.wf-tbox.is-locked'), words('His afternoon clock-in is already here. Leave it as it is.',
    'Đã có giờ vào buổi chiều. Giữ nguyên giờ này.', 'Jam masuk siang sudah tercatat. Biarkan seperti itu.'));
  await click(row.locator('.fix > button.ghost:not(.save)'), words('Minh finished on time. Click @.',
    'Minh về đúng giờ. Bấm @.', 'Minh selesai tepat waktu. Klik @.'));
  await say(row.locator('.wf-tbox:not(.is-locked)'), words('Check the clock-out. Minh finished at five in the afternoon.',
    'Kiểm tra giờ ra. Minh về lúc năm giờ chiều.', 'Periksa jam pulang. Minh selesai pukul lima sore.'));
  assert.equal(await row.locator('select.why').inputValue(), 'forgot');
  await say(row.locator('select.why'), words('Check the reason. Here it is {ui:Forgot to clock}.',
    'Kiểm tra lý do. Ở đây là {ui:Quên chấm công}.', 'Periksa alasannya. Di sini pilihannya {ui:Forgot to clock}.'),
  words('Save the correction', 'Lưu giờ đúng', 'Simpan koreksi'));
  const results = await office.action('pb.attendance.flow', 'fix_times', () => click(row.locator('button.save'),
    words('Click @ to fix this day.', 'Bấm @ để sửa ngày này.', 'Klik @ untuk memperbaiki hari ini.')));
  assert.equal(results.length, 1);
  assert.ok(results[0].ok && results[0].outcome === 'applied');
  const toast = page.locator('.o_notification[class*="pbaf-undo-toast-"]');
  const undo = toast.locator('.o_notification_buttons button');
  // Let the departing row finish moving focus. Focusing Undo then pauses
  // the product's eight-second timer without activating the button.
  await row.waitFor({ state: 'hidden' });
  await office.settle(undo);
  await undo.focus();
  assert.equal(await kit.text(undo), t('Undo', 'Hoàn tác'));
  const recent = page.locator('.pbaf-recent-t');
  await kit.step(words('Made a mistake? Choose {ui:Undo} here or in the list.',
    'Nếu lưu nhầm, chọn {ui:Hoàn tác} ở đây hoặc trong danh sách.',
    'Salah menyimpan? Pilih {ui:Undo} di sini atau di daftar.'));
  await kit.highlight(recent, { also: [undo] });
  await undo.blur();
  await kit.step(words('Open the list to check Minh’s hours.',
    'Mở danh sách để kiểm tra giờ làm của Minh.', 'Buka daftar untuk memeriksa jam kerja Minh.'));
  await kit.tap(recent);
  await toast.waitFor({ state: 'hidden' });
  const saved = page.locator('#pbaf-recent-list li').filter({ hasText: 'Minh Tran' });
  await say(saved.locator('.tm'), words('Minh’s Friday afternoon shift is saved from one to five. The exception is gone.',
    'Đã lưu giờ làm thứ Sáu của Minh từ một đến năm giờ chiều. Không còn ngoại lệ.',
    'Jam kerja Minh hari Jumat tersimpan dari pukul satu hingga lima sore. Pengecualian sudah hilang.'));
  await kit.check('Friday has a clock-out, eight hours and no time left to fix', async () => {
    const fresh = await office.call('pb.attendance.flow', 'get_control_data', [start, end]);
    const person = await office.call('pb.time.hub', 'get_person_week', [x.employee_id, start]);
    const friday = person.days.find(d => d.date === day);
    return !fresh.exceptions.some(r => r.employee_id === x.employee_id && r.date === day)
      && friday.entered === 8 && friday.delta === 0 && !friday.flags.includes('open');
  });
}
module.exports = { meta, run };
