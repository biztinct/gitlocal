const assert = require('node:assert/strict');
const { timeGuide, scene, words, nextWeekday } = require('../time-story');

const meta = timeGuide('ask-overtime-for-someone', 'overtime', 'Overtime',
  '.pbot-hero button.primary', words('Ask for overtime for someone',
    'Xin tăng ca cho nhân viên', 'Ajukan lembur untuk karyawan'),
  words(['ask for overtime for someone', 'request overtime for an employee', 'ask overtime for one of my staff',
    'add overtime for an employee'],
    ['xin tăng ca cho nhân viên', 'tạo yêu cầu làm thêm giờ cho nhân viên', 'làm thêm giờ cho nhân viên'],
    ['ajukan lembur untuk karyawan', 'minta lembur untuk staf']));

// The new request can fall in the previous month or year. Use the built-in
// waiting view without a date filter, as on the approval walkthrough.
meta.prepare = async office => {
  const waiting = office.page.locator('.wf-stage.todo');
  const toggle = office.page.locator('[data-coach="wf-ot-filters"] button.pbf-toggle');
  await toggle.waitFor();
  await waiting.press('Enter');
  await office.page.locator('.wf-stage.todo.active').waitFor();
  if (await toggle.getAttribute('aria-expanded') === 'true') {
    await toggle.press('Enter');
    await toggle.blur();
  }
  await waiting.blur();
  await office.settle(office.page.locator(meta.ready));
};

async function run(kit, { t }) {
  const { at, office, enter, show, click } = scene(kit);
  const day = nextWeekday(3, -2);
  const reason = t('Finish the stock count', 'Kiểm kê hàng cuối ngày');
  const form = at('.pbot-modal.wf-check');
  const find = form.locator('input[placeholder]');
  const person = form.locator('select').first();
  await click(meta.ready, words('In Overtime, choose @.', 'Trong Làm thêm giờ, chọn @.', 'Di Overtime, pilih @.'),
    words('Choose the person', 'Chọn nhân viên', 'Pilih karyawan'), { keyboard: true });
  await office.action('hr.employee', 'search_read', () => enter(find, 'Lan Nguyen',
    words('Type the name of the person who worked late.', 'Nhập tên người đã làm thêm giờ.',
      'Ketik nama orang yang bekerja lembur.')), ([domain], kw) => (domain || kw?.domain)?.[0]?.[2] === 'Lan Nguyen');
  await person.locator('option:text-is("Lan Nguyen")').waitFor({ state: 'attached' });
  await kit.step(words('Select Lan Nguyen from the list.', 'Chọn Lan Nguyen trong danh sách.', 'Pilih Lan Nguyen dari daftar.'));
  await kit.choose(person, 'Lan Nguyen');
  const employee = Number(await person.inputValue());
  await enter(form.locator('input[type=date]'), day, words('Enter the Wednesday when Lan worked late.',
    'Nhập ngày thứ Tư Lan làm thêm.', 'Masukkan tanggal hari Rabu saat Lan lembur.'),
  words('Enter the hours', 'Nhập số giờ', 'Masukkan jam'));
  const kind = form.locator('select').last();
  assert.equal(await kind.inputValue(), 'weekday');
  await show(kind, words('Keep the weekday option for an ordinary working day.',
    'Giữ lựa chọn ngày thường cho ngày làm việc bình thường.', 'Biarkan pilihan hari kerja untuk hari biasa.'));
  await enter(form.locator('input[type=number]'), '2', words('Enter two extra hours, not the whole shift.',
    'Nhập hai giờ làm thêm, không tính cả ca.', 'Masukkan dua jam lembur saja.'));
  await enter(form.locator('textarea'), reason, words('Explain why. Lan stayed to finish counting stock.',
    'Ghi lý do. Lan ở lại để kiểm kê hàng.', 'Tulis alasannya. Lan menyelesaikan penghitungan stok.'));
  const id = await office.action('pb.ot.desk', 'start_hours', () => click(form.locator('button.primary'),
    words('Choose @ to send the request.', 'Chọn @ để gửi yêu cầu.', 'Pilih @ untuk mengirim pengajuan.'),
    words('Check the request', 'Kiểm tra yêu cầu', 'Periksa pengajuan'), { captionTop: true }),
  args => JSON.stringify(args) === JSON.stringify([employee, day, 'weekday', 2, reason]));
  await form.waitFor({ state: 'hidden' });
  const card = at('.ot-card').filter({ hasText: 'Lan Nguyen' }).filter({ hasText: day });
  await card.waitFor({ timeout: 45000 });
  await show(card.locator('.who'), words('Check Lan’s name and the date in the waiting list.',
    'Kiểm tra tên Lan và ngày trong danh sách chờ.', 'Periksa nama Lan dan tanggal di daftar tunggu.'));
  await show(card.locator('.split'), words('The two hours still need a decision.',
    'Hai giờ này vẫn cần được duyệt.', 'Dua jam ini masih menunggu keputusan.'));
  await kit.check('Lan has exactly one submitted request for this date', async () => {
    const queue = await office.call('pb.ot.desk', 'get_queue_page', [], { filters: { status: ['submitted'] } });
    const rows = queue.rows.filter(r => r.employee.name === 'Lan Nguyen' && r.date === day);
    return rows.length === 1 && rows[0].id === id && rows[0].reason === reason &&
      rows[0].planned === 2 && rows[0].state === 'submitted' && !rows[0].attention;
  });
}
module.exports = { meta, run };
