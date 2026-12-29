const { people } = require('./common');

const meta = {
  key: 'answers.see-your-requests', group: 'Get an answer', set: 1, role: 'employee',
  title: {
    en: 'See everything you have asked for',
    vi: 'Xem tất cả yêu cầu bạn đã gửi',
    id: 'Lihat semua permintaan Anda',
  },
  ask: {
    en: ['see my requests', 'check a request'],
    vi: ['xem yêu cầu của tôi', 'kiểm tra yêu cầu'],
    id: ['lihat permintaan saya', 'periksa permintaan'],
  },
  pages: ['/my/requests'], login: people.employee.login,
};

async function run(kit, { t }) {
  const page = kit.page;
  // pb_me_portal_website/views/pbme_chrome.xml:59–68.
  const requests = page.locator('nav.o_pbme_appbar [data-tab="requests"]');
  // pb_me_portal/views/portal_templates.xml:1192–1197.
  const all = page.locator('.pbme-rq nav a[href$="/my/requests"]');
  const done = page.locator('.pbme-rq nav a[href$="/my/requests?filter=done"]');
  const doneCount = done.locator('.pbme-chip-n');
  // pb_me_portal/views/portal_templates.xml:1216–1228.
  // Both leave states use the same URL in pb_me_portal/models/pb_me_home.py:899–914.
  const rows = page.locator('[data-pbme-rows] .pbme-rq-row');
  const approvedLeave = page.locator('[data-pbme-rows] a.is-ok[href$="/my/work/leave"]');
  const title = approvedLeave.locator('.pbme-rq-title');
  const approved = approvedLeave.locator('.pbme-rq-pill--ok');
  const waitingLeave = page.locator('[data-pbme-rows] a.is-wait[href$="/my/work/leave"]');
  const waitingTitle = waitingLeave.locator('.pbme-rq-title');
  const annual = t('Annual leave', 'Nghỉ phép năm', 'Cuti tahunan');
  const sick = t('Sick leave', 'Nghỉ ốm', 'Cuti sakit');
  const approvedLabel = t('Approved', 'Đã phê duyệt', 'Disetujui');

  async function showsApprovedAnnualLeave() {
    return (await kit.text(title)).startsWith(annual + ' · ') &&
      await kit.text(approved) === approvedLabel;
  }

  await kit.step({
    en: 'Tap {ui:Requests} at the bottom of the screen.',
    vi: 'Chạm {ui:Đơn của tôi} ở cuối màn hình.',
    id: 'Ketuk {ui:Permintaan} di bagian bawah layar.',
  });
  await kit.scrollTo(requests);
  await kit.tap(requests);

  await kit.step({
    en: 'Here you can see what you asked for and where each request stands.',
    vi: 'Ở đây bạn thấy những yêu cầu đã gửi và tình trạng của từng yêu cầu.',
    id: 'Di sini Anda bisa melihat permintaan yang Anda kirim dan statusnya.',
  });
  if (!await kit.check('All shows waiting sick leave and approved annual leave', async () =>
    await all.getAttribute('aria-current') === 'page' &&
    await rows.filter({ hasText: require('../seed/samples.json')[kit.lang].question }).count() === 1 &&
    (await kit.text(waitingTitle)).startsWith(sick + ' · ') &&
    await showsApprovedAnnualLeave())) return;
  await kit.scrollTo(approvedLeave);

  await kit.step({
    en: 'Tap {ui:Done} to see requests that have already been decided.',
    vi: 'Chạm {ui:Đã xong} để xem những yêu cầu đã có kết quả.',
    id: 'Ketuk {ui:Selesai} untuk melihat permintaan yang sudah diputuskan.',
  });
  await kit.scrollTo(done);
  await kit.tap(done);

  await kit.step({
    en: 'The leave request is here because it was approved.',
    vi: 'Đơn nghỉ xuất hiện ở đây vì đã được duyệt.',
    id: 'Permintaan cuti ini ada di sini karena sudah disetujui.',
  });
  if (!await kit.check('Done keeps approved annual leave and excludes waiting leave', async () =>
    await done.getAttribute('aria-current') === 'page' &&
    Number(await kit.text(doneCount)) === await rows.count() &&
    await waitingLeave.count() === 0 && await showsApprovedAnnualLeave())) return;
  await kit.scrollTo(approvedLeave);
}

module.exports = { meta, run };
