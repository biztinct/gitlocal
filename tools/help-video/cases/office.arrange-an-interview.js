const assert = require('node:assert/strict');
const { guide, scene, words: w } = require('../hiring-story');

const meta = guide('arrange-an-interview', 'roles',
  w("Arrange an interview", "Sắp xếp phỏng vấn", "Jadwalkan wawancara"),
  w(["schedule an interview", "book an interview"], ["đặt lịch phỏng vấn", "hẹn phỏng vấn"], ["atur jadwal wawancara", "buat janji wawancara"]));

async function run(kit, { t }) {
  const { at, show, tap, click, enter, act, role, candidate, read } = scene(kit);
  const job = await role();
  const person = await candidate(at('.pbhr-kc-nm').filter({ hasText: 'An Bui' }), 'An Bui',
    w('Open An Bui’s card to arrange a meeting.', 'Mở thẻ của An Bui để hẹn gặp.', 'Buka kartu An Bui untuk mengatur pertemuan.'));
  assert.equal(person.requisition_id, job.id);
  await click(at('.pbhr-cd-acts button').filter({ hasText: t('Arrange an interview', 'Sắp xếp phỏng vấn', 'Jadwalkan wawancara') }),
    w('Choose @.', 'Chọn @.', 'Pilih @.'));
  const form = at('.pbhr-dialog:has(input[type=datetime-local])');
  const day = require('./common').nextWeekday(2);
  await enter(form.locator('input[type=datetime-local]'), day + 'T10:00',
    w('Set the local start time. Here it is ten next Tuesday.', 'Chọn giờ địa phương. Ví dụ, mười giờ sáng thứ Ba tuần sau.',
      'Pilih waktu setempat. Contohnya Selasa depan pukul sepuluh pagi.'),
    w('Set the meeting details', 'Đặt lịch gặp', 'Atur pertemuan'));
  await enter(form.locator('input[type=number]'), '45', w('Allow forty-five minutes for the conversation.',
    'Dành bốn mươi lăm phút để trao đổi.', 'Sediakan waktu empat puluh lima menit.'));
  const mode = form.locator('select').nth(1);
  await mode.selectOption('in_person');
  await show(mode, w('Choose an in-person meeting.', 'Chọn phỏng vấn trực tiếp.', 'Pilih pertemuan tatap muka.'));
  await enter(form.locator('input[type=text]').first(), 'Hanoi', w('Add the meeting place.', 'Nhập địa điểm gặp.', 'Isi tempat pertemuan.'));
  const picked = form.locator('.pbhr-picked-one').filter({ hasText: 'Minh Tran' });
  const panel = w('Choose the interviewer', 'Chọn người phỏng vấn', 'Pilih pewawancara');
  if (await picked.count()) {
    await show(picked, w('Minh Tran is already on the panel.', 'Minh Tran đã có trong hội đồng.', 'Minh Tran sudah terpilih.'), panel);
  } else {
    await form.locator('input[placeholder][type=text]').last().fill('Minh');
    await tap(form.locator('.pbhr-person').filter({ hasText: 'Minh Tran' }),
      w('Select Minh Tran as the interviewer.', 'Chọn Minh Tran để phỏng vấn.', 'Pilih Minh Tran sebagai pewawancara.'), panel,
      { keyboard: true });
  }
  await picked.waitFor();
  const saved = await act('schedule', () => click(form.locator('.pbim-modal__foot button.primary'),
    w('Choose @. Practice email is off.', 'Chọn @. Bản thực hành đã tắt email.', 'Pilih @. Email latihan dinonaktifkan.'),
    undefined, { captionTop: true }));
  await form.waitFor({ state: 'hidden' });
  if (await at('.pbhr-cd-x').isVisible()) await at('.pbhr-cd-x').press('Enter');
  // Enter on the board can reopen the last candidate. Click the tab icon.
  const interviews = at('.pbhr-role-tabs [data-help=interviews]');
  await tap(interviews, w('Open the interview list for this role.',
    'Mở danh sách phỏng vấn của vị trí này.', 'Buka daftar wawancara untuk posisi ini.'),
  w('Check the appointment', 'Kiểm tra lịch hẹn', 'Periksa jadwal'), { pointAt: interviews.locator('svg').first() });
  const card = at('.pbhr-ivcard').filter({ hasText: person.name });
  await show(card.locator('.pbhr-ivcard-date'), w('Check the saved date and time beside An’s name.',
    'Kiểm tra ngày giờ đã lưu cạnh tên An.', 'Periksa tanggal dan waktu di sebelah nama An.'));
  await kit.check('An, Minh and the chosen local time and place', async () => {
    const iv = (await read('get_requisition', job.id)).board.interviews.find(row => row.id === saved.id);
    const text = await card.innerText();
    return iv.applicant_id === person.id && iv.start === day + ' 03:00:00' && iv.stop === day + ' 03:45:00' &&
      iv.mode === 'in_person' && iv.location === 'Hanoi' && iv.panel.includes('Minh Tran') &&
      text.includes('Hanoi') && text.includes('Minh Tran') && text.includes('10:00');
  });
}
module.exports = { meta, run };
