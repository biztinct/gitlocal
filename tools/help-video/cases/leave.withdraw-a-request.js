const { people, tabs, nextWeekday } = require('./common');

const meta = {
  key: 'leave.withdraw-a-request', group: 'Leave', set: 1, role: 'employee',
  title: { en: 'Withdraw a leave request', vi: 'Rút lại đơn nghỉ phép', id: 'Tarik pengajuan cuti' },
  ask: {
    en: ['withdraw my leave', 'cancel a waiting request'],
    vi: ['rút đơn nghỉ phép', 'hủy đơn đang chờ duyệt'],
    id: ['tarik pengajuan cuti', 'batalkan cuti yang masih menunggu'],
  },
  pages: ['/my/work/leave'], login: people.employee.login,
};

async function run(kit, { t }) {
  const page = kit.page;
  const day = nextWeekday(4, 2);
  // pb_me_portal_website/views/pbme_chrome.xml:59–62; tab URL in pb_me_portal/models/pb_me_home.py:266.
  const leave = tabs(page).leave;
  // pb_ess_workforce/views/portal_templates.xml:415–425, 456–461.
  const row = page.locator('[data-pbew-leave]').filter({
    has: page.locator('.pbew-lv-when > span:first-child').filter({ hasText: day }),
  });
  const waiting = row.locator('.pbme-badge--confirm');
  const cancelled = row.locator('.pbme-badge--cancel');
  const withdraw = row.locator('form[action$="/withdraw"] button[type="submit"]');
  // pb_ess_workforce/i18n/{vi_VN,id_ID}.po. The badge style capitalizes words.
  const waitingLabel = t('Waiting approval', 'Chờ duyệt', 'Menunggu persetujuan');
  const cancelledLabel = t('Cancelled', 'Đã hủy', 'Dibatalkan');

  await kit.step({
    en: 'Tap {ui:Leave} at the bottom.',
    vi: 'Chạm {ui:Nghỉ phép} ở cuối màn hình.',
    id: 'Ketuk {ui:Cuti} di bagian bawah.',
  });
  await kit.scrollTo(leave);
  await kit.tap(leave);

  await kit.step({
    en: 'Find the request in {ui:My requests}. It must still be waiting.',
    vi: 'Tìm đơn trong {ui:Đơn của tôi}. Đơn phải còn chờ duyệt.',
    id: 'Cari permintaan di {ui:Pengajuan saya}. Permintaan harus masih menunggu persetujuan.',
  });
  if (!await kit.check('The request is waiting before withdrawal', async () => {
    await kit.scrollTo(row);
    return await waiting.isVisible() && (await kit.text(waiting)).toLowerCase() === waitingLabel.toLowerCase();
  })) return;
  const id = await row.getAttribute('data-pbew-leave');

  await kit.step({
    en: 'Tap {ui:Withdraw} on that request.',
    vi: 'Chạm {ui:Rút lại} trên đơn đó.',
    id: 'Ketuk {ui:Tarik} pada permintaan itu.',
  });
  await kit.scrollTo(withdraw);
  // pb_ess_workforce/controllers/portal.py:245–252.
  await Promise.all([
    page.waitForURL(url => url.pathname.endsWith('/my/work/leave')
      && url.searchParams.get('done') === 'leave_withdrawn', { timeout: 8000 }),
    kit.tap(withdraw),
  ]);

  await kit.step({
    en: 'The request stays in your list so you can see that it was cancelled.',
    vi: 'Đơn vẫn còn trong danh sách để bạn thấy đơn đã hủy.',
    id: 'Permintaan tetap ada di daftar agar Anda bisa melihat bahwa cuti sudah dibatalkan.',
  });
  await kit.check('The same request is now Cancelled', async () => {
    await kit.scrollTo(row);
    return await row.getAttribute('data-pbew-leave') === id && await cancelled.isVisible()
      && (await kit.text(cancelled)).toLowerCase() === cancelledLabel.toLowerCase();
  });
}

module.exports = { meta, run };
