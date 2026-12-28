const { nextWeekday, people, tabs } = require('./common');

const meta = {
  key: 'time.see-and-confirm-shifts', group: 'Time', set: 1, role: 'employee',
  title: { en: 'See and confirm your shifts', vi: 'Xem và xác nhận ca làm', id: 'Melihat dan mengonfirmasi giliran kerja' },
  ask: {
    en: ['see my shifts', 'confirm next week', 'check my schedule'],
    vi: ['xem ca làm', 'xác nhận ca tuần tới', 'xem lịch làm việc'],
    id: ['lihat giliran kerja', 'konfirmasi jadwal minggu depan', 'cek jadwal kerja'],
  },
  pages: ['/my/more', '/my/work/schedule'], login: people.employee.login,
};

async function run(kit) {
  const page = kit.page;
  // pb_me_portal_website/views/pbme_chrome.xml:59–63, tab from pb_me_portal/models/pb_me_home.py:275.
  const more = tabs(page).more;
  // pb_ess_workforce/views/portal_templates.xml:75–80 and pb_me_portal/views/portal_templates.xml:192–198.
  const schedule = page.locator('[data-pbme-group] a[href$="/my/work/schedule"]');
  // pb_ess_workforce/views/portal_templates.xml:186–229. Default view starts on the current Monday.
  const week = page.locator('.pbew-week').nth(1);
  const form = week.locator('form[action$="/my/work/schedule/ack"]').filter({
    has: page.locator(`[name="week_start"][value="${nextWeekday(1)}"]`),
  });
  const confirm = form.locator('button[type="submit"]');
  const shifts = week.locator('.pbew-shift');
  const confirmed = shifts.and(page.locator('.pbew-shift--acked'));

  await kit.step({ en: 'Tap {ui:More}.', vi: 'Chạm {ui:Khác}.', id: 'Ketuk {ui:Lainnya}.' });
  await kit.scrollTo(more);
  await kit.tap(more);

  await kit.step({
    en: 'Open {ui:My Schedule}.',
    vi: 'Mở {ui:Lịch làm việc của tôi}.',
    id: 'Buka {ui:Jadwal saya}.',
  });
  await kit.scrollTo(schedule);
  await kit.tap(schedule);

  await kit.step({
    en: 'Check your start and finish times for next week.',
    vi: 'Xem giờ bắt đầu và kết thúc các ca tuần tới.',
    id: 'Periksa jam mulai dan selesai kerja untuk minggu depan.',
  });
  if (!await kit.check('Next week has five shifts from eight in the morning to five in the afternoon', async () => {
    await form.waitFor();
    const times = await shifts.locator('.pbew-shift__t').allInnerTexts();
    if (times.length !== 5 || !times.every(time => time.trim() === '08:00 AM – 05:00 PM') ||
        await confirmed.count() !== 0) {
      throw new Error(`Expected five unconfirmed day shifts, saw ${times}`);
    }
    await kit.scrollTo(shifts.first());
    return true;
  })) return;

  // pb_ess_workforce/i18n/{vi_VN,id_ID}.po: Confirm week (%(count)s).
  await kit.step({
    en: 'Tap {ui:Confirm week} to confirm all five shifts.',
    vi: 'Chạm {ui:Xác nhận cả tuần} để xác nhận cả năm ca.',
    id: 'Ketuk {ui:Konfirmasi minggu} untuk mengonfirmasi kelima giliran kerja.',
  });
  await kit.scrollTo(confirm);
  await kit.tap(confirm);

  await kit.step({
    en: 'Now you can see that all five shifts are confirmed.',
    vi: 'Bây giờ bạn thấy cả năm ca đã được xác nhận.',
    id: 'Sekarang kelima giliran kerja sudah dikonfirmasi.',
  });
  await kit.check('The five shifts stay confirmed after reload', async () => {
    await confirmed.first().waitFor();
    await page.reload({ waitUntil: 'domcontentloaded' });
    await confirmed.first().waitFor();
    await kit.scrollTo(week.locator('.pbew-week__h > .pbew-chip--ok'));
    return await shifts.count() === 5 && await confirmed.count() === 5 && await form.count() === 0;
  });
}

module.exports = { meta, run };
