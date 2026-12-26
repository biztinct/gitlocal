const { people, tabs, nextWeekday } = require('./common');

const meta = {
  key: 'leave.holidays-and-who-is-away', group: 'Leave', set: 1, role: 'employee',
  title: {
    en: 'See public holidays and who is away',
    vi: 'Xem ngày lễ và ai đang nghỉ',
    id: 'Lihat hari libur dan siapa yang cuti',
  },
  ask: {
    en: ['when are the public holidays', 'who is away', 'leave calendar'],
    vi: ['ngày lễ là ngày nào', 'ai đang nghỉ', 'xem lịch nghỉ phép'],
    id: ['kapan hari libur', 'siapa yang sedang cuti', 'lihat kalender cuti'],
  },
  pages: ['/my/more', '/my/holidays', '/my/leave-calendar'], login: people.employee.login,
};

async function run(kit) {
  const page = kit.page;
  const awayDay = nextWeekday(1, 3);
  const holiday = nextWeekday(3, 3);
  const year = holiday.slice(0, 4);
  const month = awayDay.slice(0, 7);
  // pb_me_portal_website/views/pbme_chrome.xml:59–62; tab URL in pb_me_portal/models/pb_me_home.py:275.
  const more = tabs(page).more;
  // pb_timeoff/views/portal_holidays.xml:60–68, 101–105, 138–146.
  const holidays = page.locator('a[href$="/my/holidays"]:visible');
  const yearLink = page.locator(`.pbhp-years a[href$="/my/holidays?year=${year}"]`);
  const holidayRow = page.locator('.pbhp-row').filter({
    has: page.locator('.pbhp-n').filter({ hasText: 'Sample company holiday' }),
  });
  const holidayDate = holidayRow.locator('.pbhp-d');
  // pb_timeoff/views/portal_leave_calendar.xml:55–59, 115–123, 158–169, 177–191.
  // Link query and anchor are set in pb_timeoff/models/leave_calendar_mine.py:251–258, 384–395.
  const calendar = page.locator('a[href$="/my/leave-calendar"]:visible');
  const monthLink = page.locator(`.pblc-nav a[href*="month=${month}"]`);
  const shownMonth = page.locator('.pblc-search input[name="month"]');
  const dayLink = page.locator(`.pblc-strip a[href*="day=${awayDay}"]`);
  const colleague = page.locator('#pblc-day .pblc-name').filter({ hasText: people.colleague.name });

  await kit.step({
    en: 'Tap More at the bottom.',
    vi: 'Chạm Khác ở cuối màn hình.',
    id: 'Ketuk Lainnya di bagian bawah.',
  });
  await kit.tap(more);

  await kit.step({
    en: 'Open Public holidays. Pick the year you want to see.',
    vi: 'Mở Ngày lễ. Chọn năm bạn muốn xem.',
    id: 'Buka Hari libur nasional. Pilih tahun yang ingin Anda lihat.',
  });
  await kit.tap(holidays);
  if (!await yearLink.evaluate(link => link.classList.contains('is-on'))) await kit.tap(yearLink);

  await kit.step({
    en: 'Each holiday has a name and a date.',
    vi: 'Mỗi ngày lễ có tên và ngày cụ thể.',
    id: 'Setiap hari libur punya nama dan tanggal.',
  });
  if (!await kit.check('The public holiday list shows the practice holiday on its seeded day', async () => {
    await kit.scrollTo(holidayRow);
    return Number(await kit.text(holidayDate)) === Number(holiday.slice(-2));
  })) return;

  await kit.step({
    en: 'Tap More again.',
    vi: 'Chạm lại Khác.',
    id: 'Ketuk Lainnya lagi.',
  });
  await kit.tap(more);

  await kit.step({
    en: 'Open Leave calendar.',
    vi: 'Mở Lịch nghỉ phép.',
    id: 'Buka Kalender cuti.',
  });
  await kit.tap(calendar);

  await kit.step({
    en: 'Go to the month you want and tap a day to see who is away.',
    vi: 'Đến tháng bạn muốn xem rồi chạm một ngày để biết ai đang nghỉ.',
    id: 'Buka bulan yang Anda inginkan lalu ketuk tanggal untuk melihat siapa yang cuti.',
  });
  if (await shownMonth.inputValue() !== month) await kit.tap(monthLink);
  await kit.tap(dayLink);

  await kit.step({
    en: 'Here you can see who is away that day.',
    vi: 'Ở đây bạn thấy ai nghỉ vào ngày đó.',
    id: 'Di sini Anda bisa melihat siapa yang cuti pada hari itu.',
  });
  await kit.check('The selected calendar day lists Mai Le', async () => {
    await kit.scrollTo(colleague);
    return new URL(page.url()).searchParams.get('day') === awayDay && await colleague.isVisible();
  });
}

module.exports = { meta, run };
