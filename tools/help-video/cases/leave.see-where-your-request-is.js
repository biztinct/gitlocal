const { people, tabs, nextWeekday, leaveRow } = require('./common');

const meta = {
  key: 'leave.see-where-your-request-is', group: 'Leave', set: 1, role: 'employee',
  title: { en: 'See where your leave request is', vi: 'Xem tình trạng đơn nghỉ phép', id: 'Lihat status pengajuan cuti' },
  ask: {
    en: ['has my leave been approved', 'check leave status'],
    vi: ['đơn nghỉ đã được duyệt chưa', 'xem đơn nghỉ đang ở đâu'],
    id: ['apakah cuti saya sudah disetujui', 'cek status cuti'],
  },
  pages: ['/my/work/leave'], login: people.employee.login,
};

async function run(kit, { lang, t }) {
  const page = kit.page;
  const upcoming = nextWeekday(4, 2);
  const past = nextWeekday(1, -8);
  // pb_me_portal_website/views/pbme_chrome.xml:59–62; tab URL in pb_me_portal/models/pb_me_home.py:266.
  const leave = tabs(page).leave;
  // pb_ess_workforce/views/portal_templates.xml:407–425.
  const title = page.locator('.pbme-card:has(.pbew-lvlist) > .pbme-card-title');
  const waiting = leaveRow(page, lang, upcoming, upcoming, t('1 day', '1 ngày', '1 hari'))
    .locator('.pbme-badge--confirm');
  const approved = leaveRow(page, lang, past, nextWeekday(3, -8), t('3 days', '3 ngày', '3 hari'))
    .locator('.pbme-badge--validate');
  // pb_ess_workforce/i18n/{vi_VN,id_ID}.po. The badge style capitalizes words.
  const waitingLabel = t('Waiting approval', 'Chờ duyệt', 'Menunggu persetujuan');
  const approvedLabel = t('Approved', 'Đã duyệt', 'Disetujui');

  await kit.step({
    en: 'Tap {ui:Leave} at the bottom.',
    vi: 'Chạm {ui:Nghỉ phép} ở cuối màn hình.',
    id: 'Ketuk {ui:Cuti} di bagian bawah.',
  });
  await kit.scrollTo(leave);
  await kit.tap(leave);

  await kit.step({
    en: 'Scroll to {ui:My requests} and look for your dates.',
    vi: 'Cuộn đến {ui:Đơn của tôi} và tìm đơn theo ngày nghỉ.',
    id: 'Gulir ke {ui:Pengajuan saya} dan cari tanggal cuti Anda.',
  });
  await kit.scrollTo(title);

  await kit.step({
    en: 'The label beside this request says it is still waiting.',
    vi: 'Nhãn bên cạnh đơn cho biết đơn đang chờ duyệt.',
    id: 'Label di samping permintaan ini berarti masih menunggu persetujuan.',
  });
  if (!await kit.check('Future sick leave request shows Waiting approval', async () => {
    await kit.scrollTo(waiting);
    return await waiting.isVisible() && (await kit.text(waiting)).toLowerCase() === waitingLabel.toLowerCase();
  })) return;

  await kit.step({
    en: 'Check the older request. Its label says it was approved.',
    vi: 'Xem đơn cũ hơn. Dòng bên cạnh cho biết đơn đã được duyệt.',
    id: 'Lihat permintaan yang lebih lama. Labelnya menunjukkan bahwa cuti sudah disetujui.',
  });
  await kit.check('Earlier annual leave request shows Approved', async () => {
    await kit.scrollTo(approved);
    return await approved.isVisible() && (await kit.text(approved)).toLowerCase() === approvedLabel.toLowerCase();
  });
}

module.exports = { meta, run };
