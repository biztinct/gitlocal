const { people, isoDate, nextWeekday, dayShift } = require('./common');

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
    id: ['lupa absen masuk', 'jam absen hilang', 'perbaiki lembar waktu'],
  },
  pages: ['/my/work/timesheet'], login: people.employee.login,
};

async function run(kit, { lang, t }) {
  const page = kit.page;
  // seed/seed.py:121–130, 768–782. Fix the last working day before today.
  // On Monday, Home counts today's empty shift, but the correction is for last Friday.
  const weekday = new Date(isoDate()).getUTCDay() || 7;
  const isMonday = weekday === 1;
  const weekOffset = isMonday ? -1 : 0;
  const fixWeekday = isMonday ? 5 : Math.min(weekday - 1, 5);
  const missing = nextWeekday(fixWeekday, weekOffset);
  const week = nextWeekday(1, weekOffset);
  const path = '/my/work/timesheet';
  // pb_me_portal/views/portal_templates.xml:276–282, 628–631, URL from
  // pb_me_portal/models/pb_me_home.py:806–810.
  const need = page.locator(`[data-pbme-slot="needs"] a:is([href$="${path}"], [href*="${path}?week="])`);
  // pb_ess_workforce/views/portal_templates.xml:269–271, 286–303, 320–327.
  const previous = page.locator(`.pbew-weeknav a[href$="${path}?week=${week}"]`);
  const row = page.locator('[role="region"][aria-label] .pbew-wk tbody tr').nth(fixWeekday - 1);
  const fixLink = row.locator('a.pbew-fixlink');
  const form = page.locator(`form[action$="${path}/fix"]`);

  // pb_me_portal/i18n/{vi_VN,id_ID}.po: Home, Needs you and the one-day alert.
  await kit.step({
    en: 'On {ui:Home}, look under {ui:Needs you}. Tap {ui:1 day missing on your timesheet}.',
    vi: 'Trên {ui:Trang chủ}, xem mục {ui:Đang chờ bạn}. Chạm {ui:Bảng công thiếu 1 ngày}.',
    id: 'Di {ui:Beranda}, lihat {ui:Perlu tindakan Anda}. Ketuk {ui:1 hari hilang di lembar waktu Anda}.',
  });
  if (!await kit.check('Home shows one missing day this week', async () => {
    await need.waitFor({ timeout: 4000 });
    const summary = await kit.text(need.locator('.pbme-need-body b'));
    if (!/\b1\b/.test(summary)) throw new Error(`Expected one missing day, saw "${summary}"`);
    return true;
  })) return;
  // Keep the Home row in view while the narrator explains where to tap.
  await kit.scrollTo(need);
  await kit.highlight(need, 2500);
  await kit.endStep();
  await kit.tap(need);
  await form.waitFor({ timeout: 4000 });

  // pb_ess_workforce/i18n/{vi_VN,id_ID}.po: Previous week, My Timesheet, Request a fix.
  if (isMonday && await form.locator('input[name="week"]').inputValue() !== week) {
    await kit.step({
      en: 'To fix last Friday, tap {ui:Previous week}.',
      vi: 'Để sửa giờ chấm công thứ Sáu tuần trước, chạm {ui:Tuần trước}.',
      id: 'Untuk memperbaiki jam absen Jumat lalu, ketuk {ui:Minggu sebelumnya}.',
    });
    await kit.scrollTo(previous);
    await kit.tap(previous);
  }
  // pb_ess_workforce/views/portal_templates.xml:320–322. Wait for the selected week before reading its rows.
  await form.locator(`input[name="week"][value="${week}"]`).waitFor({ state: 'attached', timeout: 4000 });

  await kit.step({
    en: 'This is your timesheet. One day has no clock time.',
    vi: 'Đây là bảng chấm công của bạn. Có một ngày chưa ghi giờ vào và giờ ra.',
    id: 'Ini lembar waktu Anda. Ada satu hari tanpa jam absen.',
  });
  if (!await kit.check('The seeded day has scheduled hours and no worked hours', async () => {
    if (!await fixLink.isVisible()) throw new Error(`Expected a fix link for ${missing}`);
    const link = new URL(await fixLink.getAttribute('href'), page.url());
    if (link.hash !== '#fix-' + missing &&
        (link.searchParams.get('week') !== week || link.searchParams.get('fix_day') !== missing)) {
      throw new Error(`Fix must point to ${missing} in the selected week`);
    }
    // The portal renders the hours and a negative difference, but no missing badge.
    const hours = (await row.locator('td.pbme-num').allInnerTexts()).map(value => Number(value.replace(',', '.')));
    if (!(hours[0] > 0 && hours[1] === 0 && hours[2] < 0)) {
      throw new Error(`Expected scheduled hours, zero worked hours and a shortfall for ${missing}, saw ${hours}`);
    }
    await kit.scrollTo(row);
    return true;
  })) return;

  await kit.step({
    en: 'Go to {ui:Request a fix} and choose that day.',
    vi: 'Đến phần {ui:Yêu cầu điều chỉnh} và chọn ngày đó.',
    id: 'Buka bagian {ui:Minta perbaikan}, lalu pilih hari itu.',
  });
  const day = form.locator('select[name="day"]');
  await day.selectOption(missing);
  await kit.scrollTo(day);

  await kit.step({
    en: 'Choose the time you started and the time you finished.',
    vi: 'Chọn giờ bạn bắt đầu và giờ bạn kết thúc.',
    id: 'Pilih jam Anda mulai dan selesai bekerja.',
  });
  // pb_ess_workforce/views/portal_templates.xml:333–351. Show each complete time together.
  for (const [punch, hour, period] of [['check_in', '8', 'AM'], ['check_out', '5', 'PM']]) {
    const group = form.locator(`.pbew-tpick:has(select[name="${punch}_h"])`);
    const ap = group.locator(`select[name="${punch}_ap"]`);
    const twelve = await ap.isVisible();
    if (twelve !== (lang === 'en')) throw new Error('Clock picker does not match the screen language');
    const h = !twelve && period === 'PM' ? '17' : hour;
    await group.locator(`select[name="${punch}_h"]`).selectOption(h);
    await group.locator(`select[name="${punch}_m"]`).selectOption({ label: '00' });
    if (twelve) await ap.selectOption(period);
    await kit.highlight(group, 1600);
  }

  await kit.step({
    en: 'Say what happened in a few words.',
    vi: 'Viết ngắn gọn chuyện đã xảy ra.',
    id: 'Tulis singkat apa yang terjadi.',
  });
  // pb_ess_workforce/views/portal_templates.xml:353–355.
  await kit.fill(form.locator('textarea[name="reason"]'),
    t('I forgot to clock in.', 'Tôi quên chấm công vào ca.', 'Saya lupa absen masuk.'));

  // portal_templates.xml:354–358. Lan reports to Minh, who has an active login.
  // pb_ess_workforce/i18n/{vi_VN,id_ID}.po: Send to my manager.
  await kit.step({
    en: 'Tap {ui:Send to my manager}.',
    vi: 'Chạm {ui:Gửi cho quản lý}.',
    id: 'Ketuk {ui:Kirim ke atasan saya}.',
  });
  const submit = form.locator('button[type="submit"]');
  if (!await kit.check('The submit button names the manager', async () => {
    const expected = t('Send to my manager', 'Gửi cho quản lý', 'Kirim ke atasan saya');
    const actual = await kit.text(submit);
    if (actual !== expected) throw new Error(`Expected "${expected}", saw "${actual}"`);
    return true;
  })) return;
  await kit.scrollTo(submit);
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
    en: 'Your manager will check the request. Your times change once approved.',
    vi: 'Quản lý sẽ xem yêu cầu. Giờ chấm công sẽ được sửa khi yêu cầu được duyệt.',
    id: 'Atasan Anda akan memeriksa permintaan ini. Jam absen diperbaiki setelah disetujui.',
  });
  // portal_templates.xml:129–131, 299–300. The flash text comes from
  // pb_ess_workforce/controllers/portal.py:66 and i18n/{vi_VN,id_ID}.po.
  if (!await kit.check('Success message and waiting fix on the same day', async () => {
    const flash = page.locator('.pbew-flash');
    const expected = t('Your fix request was sent for approval.',
      'Yêu cầu điều chỉnh của bạn đã được gửi để chờ duyệt.',
      'Permintaan perbaikan Anda telah dikirim untuk disetujui.');
    const actual = await kit.text(flash);
    if (actual !== expected) throw new Error(`Expected "${expected}", saw "${actual}"`);
    const badge = row.locator('.pbme-badge--submitted');
    if (!await badge.isVisible() || await kit.text(badge) !== t('Waiting for approval', 'Đang chờ duyệt', 'Menunggu persetujuan')) {
      throw new Error(`Expected a submitted fix on ${missing} in the screen language`);
    }
    const times = await kit.text(row.locator('.pbew-fixtimes'));
    if (times !== dayShift(lang)) throw new Error(`Expected ${dayShift(lang)} on ${missing}, saw "${times}"`);
    await kit.scrollTo(flash);
    await kit.hold(1000);
    await kit.scrollTo(badge);
    return true;
  })) return;
  await kit.hold(1500);
}

module.exports = { meta, run };
