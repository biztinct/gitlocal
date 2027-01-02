const assert = require('node:assert/strict');
const { pay, words: w, steps, payRunName } = require('../pay-story');
const { isoDate } = require('./common');

const meta = pay('pay-a-bonus', 'awards', 'Awards', '.inc-head-actions button.pbim-btn:not(.ghost)',
  w('Add a one-off bonus to a pay run', 'Thêm khoản thưởng một lần vào đợt lương', 'Tambahkan bonus satu kali ke penggajian'),
  w(['pay a bonus', 'add a one off bonus', 'create an award'], ['trả thưởng', 'thêm tiền thưởng', 'tạo khoản thưởng'],
    ['bayar bonus', 'tambahkan bonus', 'beri bonus']));

async function run(kit, { t }) {
  const { page, office } = kit;
  const { click, say, enter, show } = steps(kit);
  const model = 'pb.incentives';
  await click(page.locator(meta.ready), w('In {ui:Awards}, choose @.', 'Trong {ui:Thưởng}, chọn @.', 'Di {ui:Awards}, pilih @.'),
    w('Choose the person', 'Chọn người nhận', 'Pilih penerima'), { keyboard: true });
  const form = page.locator('.inc-modal');
  const people = await office.action(model, 'employee_options', () => enter(form.locator('.inc-person input'), 'Lan',
    w('Start typing the name.', 'Nhập tên người nhận.', 'Mulai ketik namanya.')), args => args[0] === 'Lan');
  const lan = people.find(e => e.name === 'Lan Nguyen');
  await say(form.locator('.inc-person-row').filter({ hasText: lan.name }),
    w('Check the staff code and select Lan.', 'Kiểm tra mã rồi chọn Lan.', 'Periksa kode lalu pilih Lan.'), undefined, true);
  assert.equal(await form.locator('select').inputValue(), 'bonus');
  await say(form.locator('select'), w('Keep the bonus option for a one-time payment.',
    'Giữ lựa chọn thưởng cho khoản trả một lần.', 'Gunakan pilihan bonus untuk pembayaran satu kali.'));
  await enter(form.locator('input[type=number]'), 500000, w('Enter five hundred thousand dong.',
    'Nhập năm trăm nghìn đồng.', 'Masukkan lima ratus ribu dong.'),
  w('Set the amount and month', 'Chọn số tiền và tháng', 'Tentukan jumlah dan bulan'));
  const month = isoDate().slice(0, 7) + '-01';
  await enter(form.locator('input[type=date]'), month, w('Choose a date in the month you want to pay it.',
    'Chọn một ngày trong tháng trả thưởng.', 'Pilih tanggal di bulan pembayaran bonus.'));
  await enter(form.locator('textarea'), t('Met the sales target', 'Đạt mục tiêu bán hàng'),
    w('Explain what the bonus is for.', 'Ghi lý do thưởng.', 'Tuliskan alasan pemberian bonus.'));
  const id = await office.action(model, 'create_award', () => click(form.locator('.inc-modal-foot button:not(.ghost)'),
    w('Choose @ to save the award.', 'Chọn @ để lưu khoản thưởng.', 'Pilih @ untuk menyimpan bonus.')),
  args => args[0].employee_id === lan.id && args[0].period_month === month);
  const row = page.locator('tr').filter({ has: page.locator('.inc-who').filter({ hasText: lan.name }) });
  await office.action(model, 'submit', () => click(row.locator('.acts button'),
    w('Choose @. Approval is automatic in this example.',
      'Chọn @. Ví dụ này được duyệt tự động.', 'Pilih @. Dalam contoh ini persetujuan otomatis.'),
    w('Add it to payroll', 'Thêm vào đợt lương', 'Tambahkan ke penggajian')), args => args[0] === id);
  await row.locator('.pbim-badge.ok').waitFor();
  const opened = await office.action(model, 'preview_queue', () => click(page.locator('[data-coach="aw-put"]'), w('Once approved, choose @.',
    'Sau khi duyệt, chọn @.', 'Setelah disetujui, pilih @.'), undefined, { keyboard: true }));
  assert.ok(opened.code_ok && opened.ok && opened.run === payRunName(kit.lang));
  await form.locator('.inc-preview-code:not(.is-bad)').waitFor();
  const select = form.locator('select');
  const option = select.locator('option').filter({ hasText: payRunName(kit.lang) });
  const label = await option.evaluate(el => el.label);
  const runId = Number(await option.getAttribute('value'));
  await kit.step(w('Select this month’s draft run.', 'Chọn đợt lương nháp tháng này.', 'Pilih draf penggajian bulan ini.'));
  await kit.choose(select, label);
  const preview = form.locator('.inc-preview-sum').filter({ hasText: payRunName(kit.lang) });
  await preview.waitFor();
  const check = await office.call(model, 'preview_queue', [runId]);
  assert.ok(check.code_ok && check.ok && check.payable === 1 && check.total === 500000 && check.rows[0].id === id);
  await show(form.locator('.inc-preview-table tbody tr'), w('Check every name and amount. Only Lan is listed here.',
    'Kiểm tra từng tên và số tiền. Ở đây chỉ có Lan.', 'Periksa setiap nama dan jumlah. Di sini hanya ada Lan.'));
  const added = await office.action(model, 'confirm_queue', () => click(form.locator('.inc-modal-foot button:not(.ghost)'),
    w('Choose @ to include the bonus once.', 'Chọn @ để thêm khoản thưởng một lần.', 'Pilih @ untuk memasukkan bonus sekali.')),
  args => args[0] === runId);
  assert.deepEqual([added.ok, added.queued, added.skipped], [true, 1, 0]);
  await say(row.locator('.pbim-badge.info'), w('The bonus is in the run. It will be paid with that run.',
    'Khoản thưởng đã vào đợt lương và sẽ được trả cùng lương.',
    'Bonus masuk dalam penggajian dan akan dibayar bersama gaji.'));
  await kit.check('One bonus reached Lan’s payslip without changing base pay', async () => {
    const saved = (await office.call(model, 'get_awards_page', [])).rows.find(r => r.id === id);
    const grid = await office.call('pb.payrun.results', 'get_grid', [runId]);
    const slip = grid.rows.find(r => r.employee_id === lan.id);
    return saved.fulfilment === 'queued' && saved.run === payRunName(kit.lang) &&
      Number(slip.values.INCENTV) === 500000 && Number(slip.values.BASIC) === 18000000 && Number(slip.values.NET) === 17218500;
  });
}

module.exports = { meta, run };
