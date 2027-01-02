const { nextWeekday, people, tabs, printedDay } = require('./common');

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

async function run(kit, { lang, t }) {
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
  const rows = page.locator('[role="region"][aria-label] .pbew-wk tbody tr');
  const request = rows.filter({
    has: page.locator('td:first-child b').filter({ hasText: new RegExp(`^${printedDay(day, lang)}$`) }),
  });
  // pb_ess_workforce/views/portal_templates.xml:703–715. The date and status are at opposite ends of the row.
  const requestDate = request.locator('td:first-child');
  const state = request.locator('.pbme-badge--submitted');

  await kit.step({ en: 'Tap {ui:More}.', vi: 'Chạm {ui:Khác}.', id: 'Ketuk {ui:Lainnya}.' });
  await kit.scrollTo(more);
  await kit.tap(more);

  await kit.step({
    en: 'Open {ui:My Overtime}.',
    vi: 'Mở {ui:Tăng ca của tôi}.',
    id: 'Buka {ui:Lembur saya}.',
  });
  await kit.scrollTo(overtime);
  await kit.tap(overtime);

  await kit.step({
    en: 'Choose the day you plan to work overtime.',
    vi: 'Chọn ngày bạn muốn làm thêm giờ.',
    id: 'Pilih tanggal Anda akan lembur.',
  });
  await kit.setDate(date, day);

  await kit.finishCaption();
  await hours.fill('2');
  await kit.highlight(hours, 1200);
  const weekday = (await kind.locator('option[value="weekday"]').textContent()).trim();
  await kit.choose(kind, weekday, {
    en: `Enter two extra hours. Choose {ui:${weekday}} for the type of overtime.`,
    vi: `Nhập hai giờ làm thêm. Chọn loại tăng ca {ui:${weekday}}.`,
    id: `Isi dua jam tambahan. Pilih {ui:${weekday}} sebagai jenis lembur.`,
  });
  if (await kind.inputValue() !== 'weekday') throw new Error('Expected weekday overtime');

  await kit.step({
    en: 'Write a short reason for the extra hours.',
    vi: 'Viết ngắn gọn lý do cần làm thêm giờ.',
    id: 'Tulis alasan singkat mengapa Anda perlu lembur.',
  });
  await kit.fill(reason, t('Finish the stock count.', 'Để đếm hàng cho xong.', 'Menyelesaikan penghitungan stok.'));

  await kit.step({
    en: 'Tap {ui:Send for approval}.',
    vi: 'Chạm {ui:Gửi duyệt}.',
    id: 'Ketuk {ui:Kirim untuk persetujuan}.',
  });
  await kit.scrollTo(submit);
  await kit.tap(submit);
  if (!await kit.check('The planned overtime is two hours on the requested day', async () => {
    await request.waitFor();
    const planned = request.locator('td.pbme-num').first();
    return Number((await kit.text(planned)).replace(',', '.')) === 2;
  })) return;
  await page.reload({ waitUntil: 'domcontentloaded' });
  await requestDate.waitFor();

  await kit.step({
    en: 'Your request was sent. Find the row with your date.',
    vi: 'Yêu cầu đã được gửi. Tìm dòng có ngày bạn đã chọn.',
    id: 'Permintaan Anda sudah terkirim. Cari baris dengan tanggal yang Anda pilih.',
  });
  await kit.highlight(requestDate, 1800);

  await kit.step({
    en: 'Swipe sideways to see {ui:Waiting for approval} at the end of the row.',
    vi: 'Vuốt ngang để xem trạng thái {ui:Đang chờ duyệt} ở cuối dòng.',
    id: 'Geser ke samping untuk melihat {ui:Menunggu persetujuan} di ujung baris.',
  });
  await kit.check('The saved request is waiting for approval after reload', async () => {
    // Scroll the padded cell into view so the outline around the badge fits inside the table.
    await request.locator('td:last-child').evaluate(cell =>
      cell.scrollIntoView({ block: 'nearest', inline: 'end', behavior: 'smooth' }));
    await kit.hold(650);
    await kit.highlight(state, 1800);
    // The badge capitalizes words with CSS. Check the original translated label.
    const status = (await state.textContent()).trim();
    const expected = t('Waiting for approval', 'Đang chờ duyệt', 'Menunggu persetujuan');
    if (status !== expected) throw new Error(`Expected "${expected}", saw "${status}"`);
    return await kit.text(pending) === '1' && await rows.count() === 1;
  });
}

module.exports = { meta, run };
