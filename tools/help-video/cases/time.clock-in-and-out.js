const { people, tabs } = require('./common');

const meta = {
  key: 'time.clock-in-and-out', group: 'Time', set: 1, role: 'employee',
  title: { en: 'Clock in and clock out', vi: 'Chấm công vào ca và ra ca', id: 'Absen masuk dan pulang' },
  ask: {
    en: ['clock in', 'clock out', 'record my start and finish'],
    vi: ['vào ca', 'ra ca', 'chấm công'],
    id: ['absen masuk', 'absen pulang', 'catat jam kerja'],
  },
  pages: ['/my/more', '/my/work/clock'], login: people.employee.login,
};

async function run(kit, { lang, t }) {
  const page = kit.page;
  // pb_me_portal_website/views/pbme_chrome.xml:59–63, tab from pb_me_portal/models/pb_me_home.py:275.
  const more = tabs(page).more;
  // pb_ess_workforce/views/portal_templates.xml:69–73 and pb_me_portal/views/portal_templates.xml:192–198.
  const clock = page.locator('[data-pbme-group] a[href$="/my/work/clock"]');
  // pb_ess_workforce/views/portal_templates.xml:779–816, 830–832, 849–851.
  const live = page.locator('[data-pbew-live]');
  const form = live.locator('form[data-pbew-clock-form]');
  const button = form.locator('button[type="submit"]');
  // pb_ess_workforce/views/portal_templates.xml:812. The small Clock out control sits below the timer.
  const clockOut = button.locator('.pbew-clockbtn__cta');
  const action = form.locator('[name="action"]');
  const attendance = form.locator('[name="attendance_id"]');
  const timer = live.locator('[data-pbew-elapsed]');
  const last = live.locator('#pbew-clock-status .pbew-clock__last b');
  const punches = live.locator('.pbew-today__sub b');
  const notice = page.locator('.pbew-toast[role="status"] > span:last-child');

  await kit.step({ en: 'Tap {ui:More}.', vi: 'Chạm {ui:Khác}.', id: 'Ketuk {ui:Lainnya}.' });
  await kit.scrollTo(more);
  await kit.tap(more);

  await kit.step({
    en: 'Open {ui:Clock in / out}.',
    vi: 'Mở {ui:Vào ca / Ra ca}.',
    id: 'Buka {ui:Absen masuk / pulang}.',
  });
  await kit.scrollTo(clock);
  await kit.tap(clock);
  const previous = await kit.value(attendance);

  await kit.step({
    en: 'When you start work, tap {ui:Clock in}.',
    vi: 'Khi bắt đầu làm việc, chạm {ui:Vào ca}.',
    id: 'Saat mulai bekerja, ketuk {ui:Absen masuk}.',
  });
  if (await kit.value(action) !== 'in') throw new Error('Expected Lan to start clocked out');
  await kit.scrollTo(button);
  await kit.tap(button);

  await kit.step({
    en: 'The timer starts. It keeps running while you work.',
    vi: 'Đồng hồ bắt đầu đếm và tiếp tục chạy khi bạn làm việc.',
    id: 'Penghitung waktu mulai berjalan selama Anda bekerja.',
  });
  let started;
  if (!await kit.check('Clock-in opened a new attendance with a timer', async () => {
    await live.and(page.locator('[data-state="in"]')).waitFor();
    const message = t('You are clocked in. Have a good day.', 'Bạn đã vào ca. Chúc một ngày làm việc tốt lành.',
      'Anda sudah absen masuk. Selamat bekerja.');
    if (await kit.text(notice) !== message) throw new Error(`Expected clock-in message "${message}"`);
    started = await kit.value(attendance);
    return Number(started) > 0 && started !== previous &&
      await kit.value(action) === 'out' && await timer.isVisible();
  })) return;

  await kit.step({
    en: 'When you finish work, tap {ui:Clock out}.',
    vi: 'Khi làm việc xong, chạm {ui:Ra ca}.',
    id: 'Saat selesai bekerja, ketuk {ui:Absen pulang}.',
  });
  await kit.scrollTo(clockOut);
  await kit.tap(clockOut);

  await kit.step({
    en: 'Check your start and finish times for today.',
    vi: 'Kiểm tra giờ vào ca và ra ca hôm nay.',
    id: 'Periksa jam masuk dan pulang Anda hari ini.',
  });
  await kit.check('Clock-out closed the same attendance and shows both punches', async () => {
    await live.and(page.locator('[data-state="out"]')).waitFor();
    const message = t('You are clocked out. Your hours are on your timesheet.', 'Bạn đã ra ca. Giờ làm đã có trên bảng chấm công.',
      'Anda sudah absen pulang. Jam kerja Anda tercatat di lembar waktu.');
    if (await kit.text(notice) !== message) throw new Error(`Expected clock-out message "${message}"`);
    const times = await punches.allInnerTexts();
    if (await kit.value(attendance) !== started || await kit.value(action) !== 'in' ||
        await timer.isVisible() || times.length !== 2 ||
        !times.every(time => (lang === 'en' ? /^\d{2}:\d{2} [AP]M$/ :
          lang === 'id' ? /^\d{2}\.\d{2}$/ : /^\d{2}:\d{2}$/).test(time.trim())) ||
        await last.count() !== 1 || await kit.text(last) !== times[1].trim()) {
      throw new Error(`Expected the same attendance closed with today's two clock times, saw ${times}`);
    }
    await kit.scrollTo(punches.last());
    return true;
  });
}

module.exports = { meta, run };
