const { isoDate, nextWeekday, people, tabs } = require('./common');

const meta = {
  key: 'time.read-your-timesheet', group: 'Time', set: 1, role: 'employee',
  title: { en: 'Read your timesheet', vi: 'Xem bảng chấm công', id: 'Membaca catatan waktu Anda' },
  ask: {
    en: ['check my timesheet', 'see my hours last week', 'compare my hours'],
    vi: ['xem bảng chấm công', 'xem giờ làm tuần trước', 'so sánh giờ làm'],
    id: ['lihat catatan waktu', 'lihat jam kerja minggu lalu', 'bandingkan jam kerja'],
  },
  pages: ['/my/more', '/my/work/timesheet'], login: people.employee.login,
};

async function run(kit) {
  const page = kit.page;
  const week = nextWeekday(1, -1);
  // pb_me_portal_website/views/pbme_chrome.xml:59–63, tab from pb_me_portal/models/pb_me_home.py:275.
  const more = tabs(page).more;
  // pb_ess_workforce/views/portal_templates.xml:82–86 and pb_me_portal/views/portal_templates.xml:192–198.
  const timesheet = page.locator('[data-pbme-group] a[href$="/my/work/timesheet"]');
  // pb_ess_workforce/views/portal_templates.xml:269–296.
  const previous = page.locator(`.pbew-weeknav a[href$="/my/work/timesheet?week=${week}"]`);
  const cards = page.locator('.pbew .pbme-tiles');
  const totals = cards.locator('.pbme-tile-v');
  const monday = page.locator('.pbew-wk tbody tr').first().locator('td.pbme-num');

  await kit.step({ en: 'Tap {ui:More}.', vi: 'Chạm {ui:Khác}.', id: 'Ketuk {ui:Lainnya}.' });
  await kit.scrollTo(more);
  await kit.tap(more);

  await kit.step({
    en: 'Open {ui:My Timesheet}.',
    vi: 'Mở {ui:Bảng chấm công của tôi}.',
    id: 'Buka {ui:Catatan waktu saya}.',
  });
  await kit.scrollTo(timesheet);
  await kit.tap(timesheet);

  await kit.step({
    en: 'Tap {ui:Previous week} to see last week’s hours.',
    vi: 'Chạm {ui:Tuần trước} để xem giờ làm của tuần trước.',
    id: 'Ketuk {ui:Minggu sebelumnya} untuk melihat jam kerja minggu lalu.',
  });
  await kit.scrollTo(previous);
  await kit.tap(previous);

  // pb_ess_workforce/i18n/{vi_VN,id_ID}.po: Scheduled, Worked, Difference.
  await kit.step({
    en: 'Compare {ui:Scheduled}, {ui:Worked} and {ui:Difference}.',
    vi: 'Xem ba ô {ui:Theo lịch}, {ui:Đã làm} và {ui:Chênh lệch}.',
    id: 'Lihat tiga kotak {ui:Terjadwal}, {ui:Bekerja}, dan {ui:Selisih}.',
  });
  if (!await kit.check('Previous week totals match the practice roster and punches', async () => {
    await page.waitForURL(url => url.searchParams.get('week') === week);
    // On Monday the seed leaves last Friday without punches. Otherwise last week is complete.
    const worked = new Date(isoDate()).getUTCDay() === 1 ? 36 : 45;
    const expected = [40, worked, worked - 40];
    const actual = (await totals.allInnerTexts()).map(text => Number((text.match(/-?\d+(?:[.,]\d+)?/) || ['NaN'])[0].replace(',', '.')))  // the unit word differs by language;
    if (String(actual) !== String(expected)) throw new Error(`Expected ${expected}, saw ${actual}`);
    await kit.highlight(cards, 1800);
    return true;
  })) return;

  await kit.step({
    en: 'Each row shows the same numbers for one day. Look across to see how they compare.',
    vi: 'Mỗi dòng cho biết các số đó cho một ngày. Nhìn sang bên để so sánh.',
    id: 'Setiap baris menampilkan angka itu untuk satu hari. Lihat ke samping untuk membandingkannya.',
  });
  await kit.check('Monday has eight scheduled hours, nine clock hours and one hour difference', async () => {
    const hours = (await monday.allInnerTexts()).map(text => Number(text.replace(',', '.')));
    if (String(hours) !== '8,9,1') throw new Error(`Expected 8, 9 and 1 for Monday, saw ${hours}`);
    await kit.scrollTo(monday.last());
    return true;
  });
}

module.exports = { meta, run };
