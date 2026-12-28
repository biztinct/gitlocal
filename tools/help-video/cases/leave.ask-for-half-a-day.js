const { people, tabs, nextWeekday } = require('./common');

const meta = {
  key: 'leave.ask-for-half-a-day', group: 'Leave', set: 1, role: 'employee',
  title: { en: 'Ask for half a day', vi: 'Xin nghỉ nửa ngày', id: 'Ajukan cuti setengah hari' },
  ask: {
    en: ['half day off', 'ask for an afternoon off'],
    vi: ['xin nghỉ nửa ngày', 'xin nghỉ buổi chiều'],
    id: ['cuti setengah hari', 'ajukan cuti siang'],
  },
  pages: ['/my/work/leave'], login: people.employee.login,
};

async function run(kit, { t }) {
  const page = kit.page;
  const day = nextWeekday(2, 2);
  // pb_me_portal_website/views/pbme_chrome.xml:59–62; tab URL in pb_me_portal/models/pb_me_home.py:266.
  const leave = tabs(page).leave;
  // pb_ess_workforce/views/portal_templates.xml:512, 523–527, 535–548, 585–599, 629.
  const form = page.locator('[data-pbew-leave-form]');
  const kind = form.locator('label:has(input[name="type_id"][data-unit="half_day"])');
  const first = form.locator('[name="date_from"]');
  const last = form.locator('[name="date_to"]');
  const part = form.locator('[name="period_from"]');
  const amount = form.locator('[data-pbew-preview]:not(.is-stale) dd[data-pbew-v="amount"]');
  const send = form.locator('[data-pbew-send]');
  // pb_ess_workforce/views/portal_templates.xml:415–425; dates are ISO in models/ess_workforce.py:609–610.
  const row = page.locator('[data-pbew-leave]').filter({
    has: page.locator('.pbew-lv-when > span:first-child').filter({ hasText: day }),
  });
  const savedPart = row.locator('.pbew-lv-part');
  const waiting = row.locator('.pbme-badge--confirm');
  // pb_ess_workforce/i18n/{vi_VN,id_ID}.po. The badge style capitalizes words.
  const waitingLabel = t('Waiting approval', 'Chờ duyệt', 'Menunggu persetujuan');

  await kit.step({
    en: 'Tap {ui:Leave} at the bottom.',
    vi: 'Chạm {ui:Nghỉ phép} ở cuối màn hình.',
    id: 'Ketuk {ui:Cuti} di bagian bawah.',
  });
  await kit.scrollTo(leave);
  await kit.tap(leave);

  await kit.step({
    en: 'Under {ui:Request time off}, choose a kind of leave that allows half days.',
    vi: 'Trong mục {ui:Xin nghỉ phép}, chọn loại cho phép nghỉ nửa ngày.',
    id: 'Di {ui:Ajukan cuti}, pilih jenis cuti yang bisa diambil setengah hari.',
  });
  await kit.scrollTo(kind);
  await kit.tap(kind);

  await kit.step({
    en: 'Choose the same date for both days.',
    vi: 'Chọn cùng một ngày ở cả hai ô.',
    id: 'Pilih tanggal yang sama di kedua kolom.',
  });
  await kit.setDate(first, day);
  if (await last.inputValue() !== day) await kit.setDate(last, day);

  await kit.step({
    en: 'Choose {ui:Afternoon} to take the second half of the day off.',
    vi: 'Chọn {ui:Buổi chiều} để nghỉ vào nửa ngày sau.',
    id: 'Pilih {ui:Siang} untuk cuti pada paruh kedua hari itu.',
  });
  await part.selectOption('pm');
  await kit.highlight(part, 1200);
  // portal_templates.xml:545–548. The saved period includes the selected
  // option in a longer phrase (pb_timeoff/models/hr_leave_approval.py:409–423).
  const afternoon = (await part.locator('option[value="pm"]').textContent()).trim();

  await kit.step({
    en: 'Check that the request uses only half a day.',
    vi: 'Kiểm tra xem đơn chỉ tính nửa ngày.',
    id: 'Pastikan permintaan ini hanya memakai setengah hari cuti.',
  });
  if (!await kit.check('Preview takes half a day and allows submission', async () => {
    await amount.waitFor({ timeout: 6000 });
    await kit.scrollTo(amount);
    const days = Number((await kit.text(amount)).replace('−', '-').replace(',', '.'));
    return days === -0.5 && await part.inputValue() === 'pm' && await send.isEnabled();
  })) return;

  await kit.step({
    en: 'Tap {ui:Send for approval}.',
    vi: 'Chạm {ui:Gửi duyệt}.',
    id: 'Ketuk {ui:Kirim untuk persetujuan}.',
  });
  await kit.scrollTo(send);
  // pb_ess_workforce/controllers/portal.py:204–228.
  await Promise.all([
    page.waitForURL(url => url.pathname.endsWith('/my/work/leave')
      && url.searchParams.get('done') === 'leave_sent', { timeout: 8000 }),
    kit.tap(send),
  ]);

  await kit.step({
    en: 'Your afternoon off is now waiting for approval.',
    vi: 'Đơn xin nghỉ buổi chiều của bạn đang chờ duyệt.',
    id: 'Permintaan cuti siang Anda sedang menunggu persetujuan.',
  });
  await kit.check('Saved row shows a half-day afternoon request awaiting approval', async () => {
    await kit.scrollTo(row);
    const period = await kit.text(savedPart);
    return await waiting.isVisible() && (await kit.text(waiting)).toLowerCase() === waitingLabel.toLowerCase()
      && afternoon.length > 0 && period.toLowerCase().includes(afternoon.toLowerCase());
  });
}

module.exports = { meta, run };
