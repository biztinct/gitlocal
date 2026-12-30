const assert = require('node:assert/strict');
const { story, cues, words } = require('../office-story');
const { people, pw } = require('./common');
const cfg = require('../config');

const meta = story('send-payslips', {
  pages: ['/bizapp/action-pb_pay_hub', 'Payroll > Pay out > Payslips out'],
  hub: { key: 'pay', lens: 'deliver' }, ready: '.pbpd-run-card .nm:has-text("Sunrise")',
}, words('Send payslips to employees', 'Gửi phiếu lương cho nhân viên', 'Kirim slip gaji kepada karyawan'),
words(['send payslips', 'email pay slips', 'deliver payslips'], ['gửi phiếu lương', 'gửi phiếu lương qua email'],
  ['kirim slip gaji', 'mengirim slip gaji ke karyawan']));

function checkDelivery(result) {
  // A PDF error can roll back every delivery line. Do not dump the reply
  // (addresses and private error details) or report a misleading zero count.
  const errors = [result.block_reason, ...result.lines.map(line => line.error)];
  if (errors.some(error => /wkhtmltopdf|pdf/i.test(error))) {
    throw new Error('Could not make protected payslip PDFs. Check wkhtmltopdf on the app PATH and PyPDF2 in the app environment.');
  }
  if (result.block_reason) throw new Error('Payslip sending stopped. Check the reason in Payslips out.');
  assert.equal(result.state, 'done', 'Payslip sending did not finish. Check the approval request in Payslips out.');
  assert.deepEqual([result.sent, result.failed, result.skipped, result.held], [3, 0, 0, 0],
    'Expected three queued emails and no failed, skipped or held payslips');
}

async function run(kit) {
  const { page, office } = kit;
  const { say, click } = cues(kit);
  const card = page.locator('.pbpd-run-card').filter({ hasText: 'Sunrise ·' });
  const lane = page.locator('[data-coach="dl-slips"]');
  const model = 'pb.pay.delivery';
  await say(card.locator('.nm'), words('In Pay out, find the finished pay run.',
    'Trong Chi trả, tìm đợt lương đã hoàn tất.', 'Di Pay out, cari penggajian yang sudah selesai.'),
  words('Choose the pay run', 'Chọn đợt lương', 'Pilih penggajian'));
  await say(card.locator('.pd'), words('Check both dates. This is the period shown on the payslips.',
    'Kiểm tra hai ngày. Đây là kỳ trên phiếu lương.', 'Periksa kedua tanggal. Periode ini tertera di slip gaji.'));
  await kit.step(words('Check the number of payslips and open the run.', 'Kiểm tra số phiếu lương rồi mở đợt lương.',
    'Periksa jumlah slip gaji lalu buka penggajian.'));
  const data = await office.action(model, 'get_delivery_data', () => kit.tap(card.locator('.hc')));
  assert.ok(data.run.approved && data.run.headcount === 3 && !data.delivery.exists && data.delivery.fast_lane);
  assert.deepEqual([data.recipients.count, data.recipients.no_email_count, data.recipients.held_count], [3, 0, 0]);
  assert.deepEqual([data.validation.eligible, data.validation.excluded_count], [3, 0],
    'The practice bank preview must include all three employees. Rebuild the main snapshot.');
  const slips = await office.call('hr.payslip', 'search_read', [[['payslip_run_id', '=', data.run.id]]],
    { fields: ['employee_id', 'state', 'pb_pay_hold'] });
  assert.equal(slips.length, 3);
  const staff = await office.call('hr.employee', 'read', [slips.map(s => s.employee_id[0]), ['work_email', 'user_id']]);
  assert.deepEqual(staff.map(e => e.work_email).sort(), ['lan', 'mai', 'minh'].map(n => n + '@sunrise.example'));
  assert.ok(slips.every(s => !s.pb_pay_hold && s.state === 'done'));
  const lan = staff.find(e => e.work_email === people.employee.login);
  const slip = slips.find(s => s.employee_id[0] === lan.id);
  await say(lane.locator('.ttl'), words('Go to {ui:Payslips out}. Sending payslips does not move money.',
    'Đến {ui:Phiếu lương ra}. Gửi phiếu lương không chuyển tiền.', 'Buka {ui:Payslips out}. Mengirim slip tidak memindahkan uang.'),
  words('Check who will get a copy', 'Kiểm tra người nhận', 'Periksa penerima'));
  await say(lane.locator('.pbpd-recips .txt'), words('All three people have a work email. No pay is on hold.',
    'Cả ba người có email công việc. Không ai bị giữ lương.', 'Ketiganya punya email kantor. Tidak ada gaji yang ditahan.'));
  await say(lane.locator('.lane-h .sub'), words('Each person gets a separate PDF protected by a password.',
    'Mỗi người nhận một tệp PDF riêng có mật khẩu.', 'Setiap orang mendapat PDF sendiri dengan kata sandi.'));
  const result = await office.action(model, 'send_payslips', () => click(lane.locator('.pbpd-send-row button').first(),
    words('Click @ once.', 'Bấm @ một lần.', 'Klik @ sekali.'),
    words('Send and check', 'Gửi và kiểm tra', 'Kirim dan periksa')));
  await office.settle(lane);
  checkDelivery(result);
  await say(lane.locator('.summary .ok'), words('Three emails are queued. This does not confirm delivery.',
    'Ba thư đã vào hàng đợi. Người nhận có thể chưa nhận được thư.',
    'Tiga email masuk antrean. Email mungkin belum diterima.'));
  await say(lane.locator('.summary .bad'), words('Check for failed or skipped emails before sending anything again.',
    'Kiểm tra thư lỗi hoặc bị bỏ qua trước khi gửi lại.', 'Periksa email yang gagal atau dilewati sebelum mengirim ulang.'));
  await say(lane.locator('.pills .pill').filter({ hasText: 'Lan Nguyen' }), words(
    'Check Lan’s name and the result beside it.', 'Kiểm tra tên Lan và kết quả bên cạnh.', 'Periksa nama Lan dan hasil di sampingnya.'));
  if (!await kit.check('The same three payslips are in the saved delivery log', async () => {
    const saved = (await office.call(model, 'get_delivery_data', [data.run.id])).delivery;
    assert.deepEqual(saved.lines.map(l => l.email).sort(), staff.map(e => e.work_email).sort());
    return saved.state === 'done' && saved.lines.every(l => l.state === 'sent');
  })) return;

  // Authenticate the practice employee off-screen. No credentials or session
  // data in a frame, log or artefact. Only the employee's real page is filmed.
  assert.ok(!office.restoreLanguage && lan.user_id[0]);
  const signed = await office.rpc('/web/session/authenticate', {
    db: 'hv_demo', login: people.employee.login, password: pw(people.employee.login),
  });
  assert.equal(signed.uid, lan.user_id[0]);
  const destination = new URL(kit.language.prefix + '/my/payslips', cfg.base);
  await page.goto(destination.href);
  const actual = new URL(page.url());
  assert.equal(actual.origin + actual.pathname, destination.href);
  kit.employeePage = true;
  const row = page.locator('.pbme-pay-card').filter({ has: page.locator('a[href*="/my/payslips/' + slip.id + '"]') });
  await say(row.locator('.pbme-pay-top'), words('Here is Lan’s copy under Payslips in My Payobook. She can open it without the email.',
    'Lan có thể mở phiếu trong mục Phiếu lương của My Payobook mà không cần đợi email.',
    'Lan bisa membuka slip di Payslips pada My Payobook tanpa menunggu email.'),
  words('Find the employee copy', 'Xem phiếu của nhân viên', 'Lihat salinan karyawan'));
  await kit.check('Lan can open her own finished slip', async () =>
    await row.locator('.pbme-badge--done').isVisible() && await row.locator('a.pbme-btn--ghost').isVisible());
}
module.exports = { meta, run, checkDelivery };
