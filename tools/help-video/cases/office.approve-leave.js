const assert = require('node:assert/strict');
const { people, isoDate } = require('./common');
const { words } = require('../office');

const meta = {
  key: 'office.approve-leave', group: 'Back office', set: 5, role: 'office', shape: 'wide',
  login: people.hr.login, pages: ['/bizapp/action-pb_workforce', 'Workforce > Time Off > Approval queue'],
  workforceLens: 'timeoff',
  ready: '[data-coach="wf-leave-queue"] .q-card .nm:text-is("Lan Nguyen")',
  prepare: prepareQueue,
  title: words('Approve a leave request', 'Duyệt đơn nghỉ phép', 'Setujui pengajuan cuti'),
  ask: words(['approve leave', 'waiting leave requests', 'approve a sick day'],
    ['duyệt đơn nghỉ phép', 'đơn chờ duyệt', 'duyệt nghỉ ốm'],
    ['setujui cuti', 'pengajuan cuti yang menunggu', 'setujui cuti sakit']),
};

function requestCard(queue, page) {
  return queue.locator('.q-card').filter({ has: page.getByText(people.employee.name, { exact: true }) });
}

// Measure the rendered card in CSS pixels. A wide enough outer box can
// still have wrapped dates or a clipped balance inside its flex row.
function measureCard(card) {
  const width = card.getBoundingClientRect().width;
  const problems = [];
  if (width < 420) problems.push('card is narrower than 420 px');
  const status = card.querySelector('.r2 .st').getBoundingClientRect();
  const actions = [...card.querySelectorAll('.acts > button')];
  if (actions.length !== 2) problems.push('expected Approve and Refuse');
  for (const button of actions) {
    const b = button.getBoundingClientRect();
    if (status.left < b.right && b.left < status.right && status.top < b.bottom && b.top < status.bottom) {
      problems.push('status overlaps ' + button.title);
    }
  }
  const labels = [...card.querySelectorAll('.nm, .tchip, .r2 .span, .dur, .r2 .st, .ctx .cx')];
  for (const el of [...labels, ...actions]) {
    const r = el.getBoundingClientRect();
    const style = getComputedStyle(el);
    const line = parseFloat(style.lineHeight) || parseFloat(style.fontSize) * 1.2;
    const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
    if (!r.width || !r.height || !el.contains(hit) || el.scrollWidth > el.clientWidth + 1 ||
        (!actions.includes(el) && r.height > 1.6 * line)) {
      problems.push('wrapped, clipped or covered: ' + (el.title || el.textContent.trim()));
    }
  }
  return { width, problems };
}

async function prepareQueue(office) {
  const { page } = office;
  const queue = page.locator('[data-coach="wf-leave-queue"]');
  const row = requestCard(queue, page);
  const toggle = queue.locator('[data-coach="wf-leave-filters"] button.pbf-toggle');
  if (await toggle.getAttribute('aria-expanded') === 'true') {
    await toggle.press('Enter');
    await queue.locator('button.pbf-toggle[aria-expanded="false"]').waitFor();
  }
  const measure = async () => {
    await row.evaluate(el => el.scrollIntoView({ block: 'center', behavior: 'instant' }));
    await office.settle(row);
    return row.evaluate(measureCard);
  };
  let layout = await measure();
  const fold = page.locator('[data-coach="wf-needs"] button.pbms-dock__x');
  if (layout.problems.length && await fold.isVisible()) {
    // The dock arrow sits in the notification area. Use the keyboard.
    await fold.press('Enter');
    await page.locator('[data-coach="wf-needs"].is-collapsed').waitFor();
    layout = await measure();
  }
  assert.deepEqual(layout.problems, [], `Leave card before recording (${layout.width}px): ${layout.problems.join(', ')}`);
}

async function run(kit, { t }) {
  const { page, office } = kit;
  const say = (en, vi, id, chapter) => kit.step(words(en, vi, id), { chapter });
  const queue = page.locator('[data-coach="wf-leave-queue"]');
  const row = requestCard(queue, page);
  // Keep the pointer beside the text so it cannot cover a date or amount.
  const showDetail = target => kit.highlight(target, 900, { pointAt: row.locator('.av') });
  const readable = async where => {
    const { width, problems } = await row.evaluate(measureCard);
    return kit.check(`Readable leave card at ${where} (${width.toFixed(1)} px)`, async () => {
      assert.deepEqual(problems, []);
      return true;
    });
  };
  const day = new Date(isoDate());
  day.setUTCMonth(day.getUTCMonth() + 1, 1);
  day.setUTCDate(15 + (4 - day.getUTCDay() + 7) % 7);
  const date = day.toISOString().slice(0, 10);

  const heading = queue.locator('.panel-h .ttl');
  const title = await office.labels(heading, words('Approval queue', 'Hàng chờ phê duyệt', 'Antrean persetujuan'));
  await say(`In the ${title.en}, look for requests that still need a decision.`,
    `Trong ${title.vi}, tìm những đơn cần bạn xem xét.`,
    `Di ${title.id}, cari pengajuan yang masih perlu diputuskan.`,
    words('Find the request', 'Tìm đơn', 'Cari pengajuan'));
  await kit.highlight(heading);

  await say('Check the name first. This request is from Lan Nguyen.',
    'Kiểm tra tên trước. Đây là đơn của Lan Nguyen.',
    'Periksa namanya dulu. Pengajuan ini dari Lan Nguyen.');
  await showDetail(row.locator('.nm'));

  await say('Read the status beside the dates. This request is waiting for approval.',
    'Xem trạng thái cạnh ngày nghỉ. Đơn này Đang chờ duyệt.',
    'Lihat status di samping tanggal. Pengajuan ini Menunggu persetujuan.');
  const state = row.locator('.st');
  assert.equal(await kit.text(state), t('Waiting for approval', 'Đang chờ duyệt', 'Menunggu persetujuan'));
  await showDetail(state);

  await say('Check the type of leave. Lan has asked for sick leave.',
    'Kiểm tra loại nghỉ. Lan xin Nghỉ ốm.',
    'Periksa jenis cutinya. Lan mengajukan Cuti sakit.',
    words('Check the dates', 'Kiểm tra ngày nghỉ', 'Periksa tanggal'));
  const type = row.locator('.tchip');
  assert.equal(await kit.text(type), t('Sick leave', 'Nghỉ ốm', 'Cuti sakit'));
  await showDetail(type);

  await say('Compare the first and last dates. Here they are the same day next month.',
    'So sánh ngày bắt đầu và ngày kết thúc. Cả hai đều là cùng một ngày vào tháng sau.',
    'Bandingkan tanggal awal dan akhir. Keduanya jatuh pada hari yang sama bulan depan.');
  const dates = row.locator('.r2 .span');
  assert.equal(await kit.text(dates), date + ' → ' + date);
  await showDetail(dates);
  if (!await readable('dates')) return;

  await say('Check how much time Lan wants to take. This is one full day.',
    'Kiểm tra thời gian Lan xin nghỉ. Ở đây là một ngày trọn vẹn.',
    'Periksa lama cuti yang diminta Lan. Di sini satu hari penuh.');
  assert.match(await kit.text(row.locator('.dur')), /^1\s*[dhn]$/);
  await showDetail(row.locator('.dur'));

  await say('Compare the days left now with the days Lan would have after this request.',
    'So sánh số ngày còn lại hiện tại với số ngày Lan sẽ còn sau đơn này.',
    'Bandingkan sisa cuti sekarang dengan sisa cuti Lan setelah pengajuan ini.',
    words('Check the balance and team', 'Xem số ngày còn lại và nhóm', 'Periksa sisa cuti dan tim'));
  await showDetail(row.locator('.ctx .cx.ok'));
  if (!await readable('balance')) return;

  await say('Check if anyone else on Lan’s team will be away that day.',
    'Xem hôm đó còn ai trong nhóm của Lan nghỉ hay không.',
    'Periksa apakah ada anggota tim Lan yang juga cuti hari itu.');
  await showDetail(row.locator('.ctx .cx:has(> span)'));

  await say('Use the buttons on this request to decide for Lan alone.',
    'Dùng các nút trên đơn này để chỉ xử lý đơn của Lan.',
    'Gunakan tombol di pengajuan ini untuk memutuskan hanya pengajuan Lan.',
    words('Approve the day off', 'Duyệt ngày nghỉ', 'Setujui cuti'));
  await kit.highlight(row.locator('.acts'));

  const approve = row.locator('.acts > button.primary');
  const tick = await office.labels(approve, words('Approve', 'Phê duyệt', 'Setujui'), 'title');
  await say(`If the day off is fine, click the tick marked ${tick.en}.`,
    `Nếu đồng ý cho nghỉ, bấm dấu tích ${tick.vi}.`,
    `Jika Anda menyetujui cutinya, klik tanda centang ${tick.id}.`);
  if (!await readable('Approve')) return;
  const reply = await office.action('pb.timeoff', 'act', () => kit.tap(approve));
  assert.equal(reply.state, 'validate');
  const clear = queue.locator('.pbto-empty > .t');
  await clear.waitFor();
  assert.equal(await kit.text(clear), t('Queue clear', 'Hàng chờ trống', 'Antrean kosong'));

  await say('Lan’s request is approved. The queue is empty because it was the last one waiting.',
    'Đơn của Lan đã được duyệt. Hàng chờ trống vì đây là đơn cuối cùng.',
    'Pengajuan Lan disetujui. Antrean kosong karena ini pengajuan terakhir.');
  await kit.highlight(clear);
  await kit.check('Approved request belongs to Lan on the same date and left the queue', async () => {
    const [leave] = await office.call('hr.leave', 'read', [[reply.id],
      ['employee_id', 'state', 'request_date_from', 'request_date_to', 'number_of_days']]);
    assert.equal(await row.count(), 0);
    assert.equal(leave.employee_id[1], people.employee.name);
    return reply.ok && leave.state === 'validate' && leave.number_of_days === 1 &&
      leave.request_date_from === date && leave.request_date_to === date;
  });
}

module.exports = { meta, run, measureCard };
