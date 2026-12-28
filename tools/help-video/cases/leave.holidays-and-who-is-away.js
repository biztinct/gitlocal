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

async function run(kit, { lang }) {
  const page = kit.page;
  const awayDay = nextWeekday(1, 3);
  const holiday = nextWeekday(3, 3);
  const year = holiday.slice(0, 4);
  const awayMonth = awayDay.slice(0, 7);
  // pb_me_portal_website/views/pbme_chrome.xml:59–62; tab URL in pb_me_portal/models/pb_me_home.py:275.
  const more = tabs(page).more;
  // pb_timeoff/views/portal_holidays.xml:60–68, 101–105, 138–146.
  const holidays = page.locator('a[href$="/my/holidays"]:visible');
  const yearLink = page.locator(`.pbhp-years a[href$="/my/holidays?year=${year}"]`);
  const holidayRow = page.locator('.pbhp-row').filter({
    has: page.locator('.pbhp-n').filter({ hasText: 'Sample company holiday' }),
  });
  const activeYear = page.locator('.pbhp-years a.is-on');
  const holidayDay = holidayRow.locator('.pbhp-d');
  const holidayMonth = holidayRow.locator('.pbhp-m');
  // pb_timeoff/views/portal_leave_calendar.xml:55–59, 115–123, 158–169, 177–194.
  // Link query and anchor are set in pb_timeoff/models/leave_calendar_mine.py:251–258, 384–395.
  const calendar = page.locator('a[href$="/my/leave-calendar"]:visible');
  const monthLink = page.locator(`.pblc-nav a[href*="month=${awayMonth}"]`);
  const calendarMonth = page.locator('.pblc-search input[name="month"]');
  const dayLink = page.locator(`.pblc-strip a[href*="day=${awayDay}"]`);
  const colleagueRow = page.locator('#pblc-day .pblc-li').filter({
    has: page.locator('.pblc-name').filter({ hasText: people.colleague.name }),
  });
  const awayDates = colleagueRow.locator('.pblc-sub');

  await kit.step({
    en: 'Tap {ui:More} at the bottom.',
    vi: 'Chạm {ui:Khác} ở cuối màn hình.',
    id: 'Ketuk {ui:Lainnya} di bagian bawah.',
  });
  await kit.scrollTo(more);
  await kit.tap(more);

  // pb_timeoff/i18n/id_ID.po:2944–2950 translates the office label only.
  // Both the employee menu and the page heading still say Public holidays.
  await kit.step({
    en: 'Open {ui:Public holidays}. Pick the year you want to see.',
    vi: 'Mở {ui:Ngày lễ}. Chọn năm bạn muốn xem.',
    id: 'Buka {ui:Public holidays}. Pilih tahun yang ingin Anda lihat.',
  });
  await kit.scrollTo(holidays);
  await kit.tap(holidays);
  if (!await yearLink.evaluate(link => link.classList.contains('is-on'))) {
    await kit.scrollTo(yearLink);
    await kit.tap(yearLink);
  }

  await kit.step({
    en: 'Each holiday has a name and a date.',
    vi: 'Mỗi ngày lễ có tên và ngày cụ thể.',
    id: 'Setiap hari libur punya nama dan tanggal.',
  });
  if (!await kit.check('The practice holiday shows the seeded year, month and day', async () => {
    await kit.scrollTo(holidayRow);
    // pb_timeoff/models/pb_holidays.py:351–363 uses MMM. Include the day
    // when formatting so Vietnamese gives the date form "thg 1" for January.
    const date = new Date(holiday);
    const format = new Intl.DateTimeFormat(lang, { timeZone: 'UTC', month: 'short', day: 'numeric' });
    const expectedMonth = format.formatToParts(date).find(part => part.type === 'month').value;
    const shownYear = await kit.text(activeYear);
    const shownMonth = await kit.text(holidayMonth);
    const shownDay = await kit.text(holidayDay);
    if (shownYear !== year || shownMonth.toLowerCase() !== expectedMonth.toLowerCase()
      || Number(shownDay) !== date.getUTCDate()) {
      throw new Error(`Expected holiday on ${holiday}, saw ${shownDay} ${shownMonth} ${shownYear}`);
    }
    return true;
  })) return;

  await kit.step({
    en: 'Tap {ui:More} again.',
    vi: 'Chạm lại {ui:Khác}.',
    id: 'Ketuk {ui:Lainnya} lagi.',
  });
  await kit.scrollTo(more);
  await kit.tap(more);

  await kit.step({
    en: 'Open {ui:Leave calendar}.',
    vi: 'Mở {ui:Lịch nghỉ phép}.',
    id: 'Buka {ui:Kalender cuti}.',
  });
  await kit.scrollTo(calendar);
  await kit.tap(calendar);

  await kit.step({
    en: 'Go to the month you want and tap a day to see who is away.',
    vi: 'Đến tháng bạn muốn xem rồi chạm một ngày để biết ai đang nghỉ.',
    id: 'Buka bulan yang Anda inginkan lalu ketuk tanggal untuk melihat siapa yang cuti.',
  });
  if (await calendarMonth.inputValue() !== awayMonth) {
    await kit.scrollTo(monthLink);
    await kit.tap(monthLink);
  }
  await kit.scrollTo(dayLink);
  await kit.tap(dayLink);

  await kit.step({
    en: 'Here you can see who is away that day.',
    vi: 'Ở đây bạn thấy ai nghỉ vào ngày đó.',
    id: 'Di sini Anda bisa melihat siapa yang cuti pada hari itu.',
  });
  await kit.check('The selected calendar day lists Mai Le', async () => {
    await kit.scrollTo(colleagueRow);
    return new URL(page.url()).searchParams.get('day') === awayDay && await awayDates.isVisible();
  });
}

module.exports = { meta, run };
