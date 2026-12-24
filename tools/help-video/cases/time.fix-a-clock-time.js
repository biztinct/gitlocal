const { people, isoDate } = require('./common');

const meta = {
  key: 'time.fix-a-clock-time', group: 'Time', set: 1, role: 'employee',
  title: {
    en: 'Ask to fix a wrong or missing clock time',
    vi: 'Yêu cầu điều chỉnh giờ chấm công sai hoặc thiếu',
    id: 'Meminta perbaikan jam absen yang salah atau terlewat',
  },
  ask: {
    en: ['forgot to clock in', 'missing clock time', 'fix my timesheet'],
    vi: ['quên chấm công', 'thiếu giờ chấm công', 'sửa bảng chấm công'],
    id: ['lupa absen masuk', 'jam absen hilang', 'perbaiki timesheet'],
  },
  pages: ['/my/work/timesheet'], login: people.employee.login,
};

async function run(kit, { t }) {
  const page = kit.page;
  const today = new Date(isoDate());
  const weekday = today.getUTCDay() || 7;
  const back = weekday === 1 ? 3 : weekday === 7 ? 2 : 1;
  const missing = isoDate(-back);
  const dayIndex = (new Date(missing).getUTCDay() + 6) % 7;
  const week = isoDate(-back - dayIndex);
  const lastWeek = back >= weekday;
  const path = '/my/work/timesheet';
  // pb_me_portal/views/portal_templates.xml:276–281, URL from
  // pb_me_portal/models/pb_me_home.py:801–806.
  const need = page.locator(`[data-pbme-slot="needs"] a[href$="${path}"]`);
  // pb_ess_workforce/views/portal_templates.xml:269–271, 286–303, 320–327.
  const previous = page.locator(`.pbew-weeknav a[href$="${path}?week=${week}"]`);
  const row = page.locator('.pbew-wk tbody tr').nth(dayIndex);
  const fixLink = row.locator(`a[href="#fix-${missing}"]`);
  const form = page.locator(`form[action$="${path}/fix"]`);

  // pb_me_portal/i18n/vi_VN.po: Home, Needs you, Timesheet.
  await kit.step({
    en: 'On Home, look under Needs you. Tap the line about your timesheet.',
    vi: 'Trên Trang chủ, xem mục Đang chờ bạn. Chạm dòng về Bảng công.',
    id: 'Di Home, lihat bagian Needs you. Ketuk baris tentang timesheet Anda.',
  });
  if (!await kit.check('Home has a Needs you link for missing clock time', async () => {
    await need.waitFor({ timeout: 4000 });
    return true;
  })) return;
  await kit.tap(need);
  await form.waitFor({ timeout: 4000 });

  // pb_ess_workforce/i18n/vi_VN.po: Previous week, My Timesheet, Request a fix.
  if (lastWeek) {
    await kit.step({
      en: 'The missing day was last week. Tap Previous week.',
      vi: 'Ngày thiếu giờ chấm công nằm ở tuần trước. Chạm Tuần trước.',
      id: 'Jam absen yang hilang ada di minggu lalu. Ketuk Previous week.',
    });
    await kit.tap(previous);
    await form.waitFor({ timeout: 4000 });
  }

  await kit.step({
    en: 'This is your timesheet. One day has no clock time.',
    vi: 'Đây là Bảng chấm công của tôi. Có một ngày thiếu giờ chấm công.',
    id: 'Ini My Timesheet Anda. Ada satu hari tanpa jam absen.',
  });
  if (!await kit.check('The seeded day has scheduled hours and no worked hours', async () => {
    if (!await fixLink.isVisible()) throw new Error(`Expected a fix link for ${missing}`);
    // The portal renders the hours and a negative difference, but no missing badge.
    const hours = (await row.locator('td.pbme-num').allInnerTexts()).map(value => Number(value.replace(',', '.')));
    if (!(hours[0] > 0 && hours[1] === 0 && hours[2] < 0)) {
      throw new Error(`Expected scheduled hours, zero worked hours and a shortfall for ${missing}, saw ${hours}`);
    }
    await kit.scrollTo(row);
    return true;
  })) return;

  await kit.step({
    en: 'Go to Request a fix and choose that day.',
    vi: 'Đến phần Yêu cầu điều chỉnh và chọn ngày đó.',
    id: 'Buka bagian Request a fix, lalu pilih hari itu.',
  });
  const day = form.locator('select[name="day"]');
  await kit.highlight(day);
  await day.selectOption(missing);

  await kit.step({
    en: 'Choose the time you started and the time you finished.',
    vi: 'Chọn giờ bạn bắt đầu và giờ bạn kết thúc.',
    id: 'Pilih jam Anda mulai dan selesai bekerja.',
  });
  // portal_templates.xml:336–350. Select by value in either screen language.
  for (const [punch, hour, period] of [['check_in', '8', 'AM'], ['check_out', '5', 'PM']]) {
    for (const [part, value] of [['h', hour], ['m', '00'], ['ap', period]]) {
      const field = form.locator(`select[name="${punch}_${part}"]`);
      await kit.highlight(field, 450);
      await field.selectOption(value);
    }
  }

  await kit.step({
    en: 'Say what happened in a few words.',
    vi: 'Viết ngắn gọn chuyện đã xảy ra.',
    id: 'Tulis singkat apa yang terjadi.',
  });
  await kit.fill(form.locator('textarea[name="reason"]'), t('I forgot to clock in.', 'Tôi quên chấm công vào ca.'));

  // portal_templates.xml:354–358. Lan reports to Minh, who has an active login.
  // pb_ess_workforce/i18n/vi_VN.po: Send to my manager.
  await kit.step({
    en: 'Tap Send to my manager.',
    vi: 'Chạm Gửi cho quản lý.',
    id: 'Ketuk Send to my manager.',
  });
  const submit = form.locator('button[type="submit"]');
  if (!await kit.check('The request goes to the manager', async () => {
    const expected = t('Send to my manager', 'Gửi cho quản lý');
    const actual = await kit.text(submit);
    if (actual !== expected) throw new Error(`Expected "${expected}", saw "${actual}"`);
    return true;
  })) return;
  if (!await kit.check('The fix form submits without a server error', async () => {
    const [posted] = await Promise.all([
      page.waitForResponse(response => response.request().method() === 'POST'
        && new URL(response.url()).pathname.endsWith(path + '/fix'), { timeout: 8000 }),
      kit.tap(submit),
    ]);
    const status = posted.status();
    if (status < 300 || status >= 400) throw new Error(`Expected redirect after saving, saw HTTP ${status}`);
    await page.waitForURL(url => url.pathname.endsWith(path)
      && url.searchParams.get('done') === 'fix_sent'
      && url.searchParams.get('week') === week, { waitUntil: 'domcontentloaded', timeout: 4000 });
    return true;
  })) return;

  await kit.step({
    en: 'Done. Your manager checks it. The day is fixed when it is approved.',
    vi: 'Xong. Quản lý sẽ xem yêu cầu. Ngày công sẽ được sửa khi yêu cầu được duyệt.',
    id: 'Selesai. Atasan Anda akan memeriksanya. Jam absen diperbaiki setelah disetujui.',
  });
  // portal_templates.xml:129–131, 299–300. The flash text comes from
  // pb_ess_workforce/controllers/portal.py:66 and i18n/vi_VN.po.
  if (!await kit.check('Success message and waiting fix on the same day', async () => {
    const flash = page.locator('.pbew-flash');
    const expected = t('Your fix request was sent for approval.',
      'Yêu cầu điều chỉnh của bạn đã được gửi để chờ duyệt.');
    const actual = await kit.text(flash);
    if (actual !== expected) throw new Error(`Expected "${expected}", saw "${actual}"`);
    const badge = row.locator('.pbme-badge--submitted');
    if (!await badge.isVisible()) throw new Error(`Expected a waiting fix on ${missing}`);
    const times = await kit.text(row.locator('.pbew-fixtimes'));
    if (times !== '08:00 AM – 05:00 PM') throw new Error(`Expected 08:00 AM – 05:00 PM on ${missing}, saw "${times}"`);
    await kit.scrollTo(flash);
    await kit.hold(1000);
    await kit.scrollTo(badge);
    return true;
  })) return;
  await kit.hold(1500);
}

module.exports = { meta, run };
