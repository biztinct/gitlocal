const { nextWeekday, people, tabs } = require('./common');

const meta = {
  key: 'time.ask-for-overtime', group: 'Time', set: 1, role: 'employee',
  title: { en: 'Ask for overtime', vi: 'Xin làm thêm giờ', id: 'Mengajukan lembur' },
  ask: {
    en: ['request overtime', 'ask to work extra hours', 'send overtime for approval'],
    vi: ['xin tăng ca', 'đăng ký làm thêm giờ', 'gửi duyệt tăng ca'],
    id: ['ajukan lembur', 'minta jam tambahan', 'kirim permintaan lembur'],
  },
  pages: ['/my/more', '/my/work/overtime'], login: people.employee.login,
};

async function run(kit, { t }) {
  const page = kit.page;
  const day = nextWeekday(2);
  // pb_me_portal_website/views/pbme_chrome.xml:59–63, tab from pb_me_portal/models/pb_me_home.py:275.
  const more = tabs(page).more;
  // pb_ess_workforce/views/portal_templates.xml:95–100 and pb_me_portal/views/portal_templates.xml:192–198.
  const overtime = page.locator('[data-pbme-group] a[href$="/my/work/overtime"]');
  // pb_ess_workforce/views/portal_templates.xml:675–687, 698–715.
  const form = page.locator('form[action$="/my/work/overtime/send"]');
  const date = form.locator('[name="day"]');
  const hours = form.locator('[name="hours"]');
  const kind = form.locator('[name="kind"]');
  const reason = form.locator('[name="reason"]');
  const submit = form.locator('button[type="submit"]');
  const pending = page.locator('.pbew .pbme-tiles .pbme-tile-v').nth(1);
  const rows = page.locator('.pbew-wk tbody tr');
  const request = rows.filter({ has: page.locator('td:first-child b').filter({ hasText: new RegExp(`^${day}$`) }) });

  await kit.step({ en: 'Tap More.', vi: 'Chạm Khác.', id: 'Ketuk Lainnya.' });
  await kit.tap(more);

  await kit.step({
    en: 'Open My Overtime.',
    vi: 'Mở Tăng ca của tôi.',
    id: 'Buka Lembur saya.',
  });
  await kit.tap(overtime);

  await kit.step({
    en: 'Choose the day, enter how many extra hours you need and choose the kind of overtime.',
    vi: 'Chọn ngày, nhập số giờ cần làm thêm và chọn loại tăng ca.',
    id: 'Pilih tanggal, isi jumlah jam tambahan, lalu pilih jenis lembur.',
  });
  await kit.setDate(date, day);
  await kit.fill(hours, '2');
  await kit.highlight(kind);
  await kind.selectOption('weekday');

  await kit.step({
    en: 'Write a short reason for the extra hours.',
    vi: 'Viết ngắn gọn lý do cần làm thêm giờ.',
    id: 'Tulis alasan singkat mengapa Anda perlu lembur.',
  });
  await kit.fill(reason, t('Finish the stock count.', 'Để đếm hàng cho xong.', 'Menyelesaikan penghitungan stok.'));

  await kit.step({
    en: 'Tap Send for approval.',
    vi: 'Chạm Gửi duyệt.',
    id: 'Ketuk Kirim untuk persetujuan.',
  });
  await kit.tap(submit);

  await kit.step({
    en: 'Your request now shows two hours. It is waiting for approval.',
    vi: 'Bạn thấy yêu cầu làm thêm hai giờ. Yêu cầu đang chờ duyệt.',
    id: 'Permintaan dua jam lembur sudah muncul dan sedang menunggu persetujuan.',
  });
  if (!await kit.check('The planned overtime is two hours on the requested day', async () => {
    await request.waitFor();
    const planned = request.locator('td.pbme-num').first();
    return Number((await kit.text(planned)).replace(',', '.')) === 2;
  })) return;
  await kit.check('Exactly one request is awaiting approval after reload', async () => {
    await page.reload({ waitUntil: 'domcontentloaded' });
    const state = request.locator('.pbme-badge--submitted');
    await kit.scrollTo(state);
    return await kit.text(pending) === '1' && await rows.count() === 1;
  });
}

module.exports = { meta, run };
