const { people, tabs, nextWeekday, leaveRow } = require('./common');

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

async function run(kit, { lang, t }) {
  const page = kit.page;
  const day = nextWeekday(2, 2);
  // pb_me_portal_website/views/pbme_chrome.xml:59–62; tab URL in pb_me_portal/models/pb_me_home.py:266.
  const leave = tabs(page).leave;
  // pb_ess_workforce/views/portal_templates.xml:512, 523–527, 535–548, 585–599, 629.
  const form = page.locator('[data-pbew-leave-form]');
  const kind = form.locator('label:has(input[name="type_id"][data-unit="half_day"])');
  const first = form.locator('[name="date_from"]');
  const last = form.locator('[name="date_to"]');
  const part = form.locator('[data-pbew-part="half_day"] select[data-pbew-pfrom]');
  const amount = form.locator('[data-pbew-preview]:not(.is-stale) dd[data-pbew-v="amount"]');
  const send = form.locator('[data-pbew-send]');
  const periodLabel = t('Half day, afternoon', 'Nửa ngày, buổi chiều', 'Setengah hari, siang');
  const row = leaveRow(page, lang, day, day, periodLabel);
  const savedPart = row.locator('.pbew-lv-part');
  const waiting = row.locator('.pbme-badge--confirm');
  // pb_ess_workforce/i18n/{vi_VN,id_ID}.po. Check the label as well as the state class.
  const waitingLabel = t('Waiting for approval', 'Đang chờ duyệt', 'Menunggu persetujuan');

  await kit.step({
    en: 'Tap {ui:Leave} at the bottom.',
    vi: 'Chạm {ui:Nghỉ phép} ở cuối màn hình.',
    id: 'Ketuk {ui:Cuti} di bagian bawah.',
  });
  await kit.scrollTo(leave);
  await kit.tap(leave);

  await kit.finishCaption();
  if (await kit.text(kind.locator('.pbew-kc-n')) !== t('Sick leave', 'Nghỉ ốm', 'Cuti sakit')) {
    throw new Error('Expected the half-day choice to be sick leave');
  }
  await kit.tap(kind);
  await kit.present(kind, {
    en: 'Under {ui:Request time off}, choose {ui:Sick leave} for this half day.',
    vi: 'Trong mục {ui:Xin nghỉ phép}, chọn {ui:Nghỉ ốm} để xin nghỉ nửa ngày.',
    id: 'Di {ui:Ajukan cuti}, pilih {ui:Cuti sakit} untuk cuti setengah hari.',
  });
  if (!await kind.locator('input[name="type_id"]').isChecked()) throw new Error('Sick leave was not selected');

  await kit.step({
    en: 'Choose the same date for both days.',
    vi: 'Chọn cùng một ngày ở cả hai ô.',
    id: 'Pilih tanggal yang sama di kedua kolom.',
  });
  await kit.setDate(first, day);
  if (await last.inputValue() !== day) await kit.setDate(last, day);

  await kit.step({
    en: 'Under {ui:Part of the day}, choose {ui:Afternoon}.',
    vi: 'Trong mục {ui:Buổi nghỉ}, chọn {ui:Buổi chiều}.',
    id: 'Di bagian {ui:Waktu cuti}, pilih {ui:Siang}.',
  });
  await part.selectOption('pm');
  await kit.highlight(part, 1200);
  // portal_templates.xml:545–548. The saved period includes the selected
  // option in a longer phrase (pb_timeoff/models/hr_leave_approval.py:409–423).
  const afternoon = (await part.locator('option[value="pm"]').textContent()).trim();

  await kit.step({
    en: 'Check that the request uses only half a day.',
    vi: 'Kiểm tra xem đơn chỉ tính nửa ngày.',
    id: 'Pastikan pengajuan ini hanya memakai setengah hari cuti.',
  });
  if (!await kit.check('Preview takes half a day and allows submission', async () => {
    await amount.waitFor({ timeout: 6000 });
    await kit.scrollTo(amount);
    const days = Number((await kit.text(amount)).replace('−', '-').replace(',', '.'));
    return days === -0.5 && await part.inputValue() === 'pm' && await send.isEnabled();
  })) return;

  await kit.present(send, {
    en: 'Tap {ui:Send for approval}.',
    vi: 'Chạm {ui:Gửi duyệt}.',
    id: 'Ketuk {ui:Kirim untuk persetujuan}.',
  });
  // pb_ess_workforce/controllers/portal.py:204–228.
  await Promise.all([
    page.waitForURL(url => url.pathname.endsWith('/my/work/leave')
      && url.searchParams.get('done') === 'leave_sent', { timeout: 8000 }),
    kit.tap(send),
  ]);

  await kit.step({
    en: 'Your afternoon off is now waiting for approval.',
    vi: 'Đơn xin nghỉ buổi chiều của bạn đang chờ duyệt.',
    id: 'Pengajuan cuti siang Anda sedang menunggu persetujuan.',
  });
  await kit.check('Saved row shows a half-day afternoon request awaiting approval', async () => {
    await kit.scrollTo(row);
    const period = await kit.text(savedPart);
    return await waiting.isVisible() && (await kit.text(waiting)).toLowerCase() === waitingLabel.toLowerCase()
      && afternoon === t('Afternoon', 'Buổi chiều', 'Siang') && period === periodLabel;
  });
}

module.exports = { meta, run };
