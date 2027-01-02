const assert = require('node:assert/strict');
const { pay, words: w, steps } = require('../pay-story');
const { isoDate } = require('./common');

const meta = pay('give-a-loan', 'loans', 'Loans', '.pbln-head-actions button:not(.ghost)',
  w('Set up a loan or salary advance', 'Lập khoản vay hoặc tạm ứng lương', 'Buat pinjaman atau uang muka gaji'),
  w(['give a loan', 'set up a salary advance', 'create an employee loan'],
    ['cho nhân viên vay', 'lập khoản vay', 'tạo tạm ứng lương'],
    ['beri pinjaman', 'buat pinjaman karyawan', 'berikan uang muka gaji']));

// Prepare the fixed lines before capture. The two button names still come
// from the live screen, so their captions are built at the point of use.
const lines = {
  search: w('Type the first few letters of the name.', 'Nhập vài chữ đầu của tên.', 'Ketik beberapa huruf awal nama.'),
  select: w('Check the staff code and select Lan.', 'Kiểm tra mã nhân viên rồi chọn Lan.', 'Periksa kode karyawan dan pilih Lan.'),
  kind: w('Choose a loan or a salary advance. We will use a loan.',
    'Chọn khoản vay hoặc tạm ứng lương. Ở đây dùng khoản vay.',
    'Pilih pinjaman atau uang muka gaji. Kita gunakan pinjaman.'),
  amount: w('Enter three million dong. Repayments start next month.',
    'Nhập ba triệu đồng. Bắt đầu trả nợ từ tháng sau.',
    'Masukkan tiga juta dong. Angsuran dimulai bulan depan.'),
  each: w('Set the amount to take from pay each month to one million dong.',
    'Nhập một triệu đồng để trừ vào lương mỗi tháng.', 'Masukkan satu juta dong untuk dipotong tiap bulan.'),
  preview: w('Check for three equal payments and the right end month.',
    'Kiểm tra ba kỳ trả bằng nhau và tháng kết thúc.', 'Periksa tiga angsuran yang sama dan bulan terakhir.'),
  reason: w('Check how to handle the balance if Lan leaves. Add the loan reason.',
    'Kiểm tra cách xử lý dư nợ nếu Lan nghỉ việc. Ghi lý do vay.',
    'Periksa penanganan sisa pinjaman jika Lan keluar. Isi alasan pinjaman.'),
  balance: w('Check the balance. Recording a loan does not transfer the money.',
    'Kiểm tra dư nợ. Ghi khoản vay không chuyển tiền.', 'Periksa saldo. Mencatat pinjaman tidak mentransfer uang.'),
};
meta.prepareNarration = () => Object.values(lines);

async function run(kit, { t }) {
  const { page, office } = kit;
  const { click, say, enter, show } = steps(kit);
  const model = 'pb.loans';
  await click(page.locator(meta.ready), w('In {ui:Loans}, choose @.', 'Trong {ui:Khoản vay}, chọn @.', 'Di {ui:Loans}, pilih @.'),
    w('Choose the borrower', 'Chọn người vay', 'Pilih peminjam'), { keyboard: true });
  const form = page.locator('.pbln-modal');
  // This is a scrolling dialog. Frame the whole section before its cue,
  // including the heading for the borrower and the buttons for saving.
  const frame = async edge => {
    const section = form.locator('.pbln-modal-' + edge);
    await office.settle(section);
    await section.evaluate((el) => {
      const modal = el.closest('.pbln-modal');
      modal.scrollTo({ top: el.classList.contains('pbln-modal-head') ? 0 : modal.scrollHeight,
        behavior: 'instant' });
      const box = el.getBoundingClientRect(), panel = modal.getBoundingClientRect();
      if (box.top < Math.max(0, panel.top) - 1 || box.bottom > Math.min(innerHeight, panel.bottom) + 1) {
        throw new Error('Loan dialog section is clipped');
      }
    });
  };
  await frame('head');
  const matches = await office.action(model, 'employee_options',
    () => enter(form.locator('.pbln-person input'), 'Lan', lines.search), args => args[0] === 'Lan');
  const lan = matches.find(e => e.name === 'Lan Nguyen');
  assert.equal(lan.currency, 'VND');
  await say(form.locator('.pbln-person-row').filter({ hasText: lan.name }), lines.select, undefined, true);
  await say(form.locator('.pbln-field').first().locator('.on'), lines.kind);
  const numbers = form.locator('input[type=number]');
  const amount = numbers.first();
  const firstMonth = form.locator('input[type=month]');
  await amount.fill('3000000');
  assert.equal(await amount.inputValue(), '3000000');
  const start = new Date(isoDate().slice(0, 7) + '-01T00:00:00Z');
  start.setUTCMonth(start.getUTCMonth() + 1);
  assert.equal(await firstMonth.inputValue(), start.toISOString().slice(0, 7));
  await show(amount, lines.amount, w('Plan repayments', 'Lập kế hoạch trả nợ', 'Atur angsuran'),
    { also: [firstMonth], park: true });
  const plan = await office.action(model, 'plan_preview', () => enter(numbers.nth(1), 1000000, lines.each),
    args => Number(args[0].plan_amount) === 1000000);
  assert.deepEqual([plan.ok, plan.each, plan.months, plan.last], [true, 1000000, 3, 1000000]);
  await say(form.locator('.pbln-preview-sum'), lines.preview);
  const reason = t('Travel to work', 'Chi phí đi làm');
  const note = form.locator('textarea');
  await note.fill(reason);
  assert.equal(await note.inputValue(), reason);
  await frame('foot');
  await show(note, lines.reason, w('Save and check', 'Lưu và kiểm tra', 'Simpan dan periksa'),
    { also: [form.locator('.pbln-field').last().locator('.on')], park: true });
  await frame('foot');
  const loan = await office.action(model, 'create_loan', () => click(form.locator('.pbln-modal-foot button:not(.ghost)'),
    w('Choose @. This example needs no second person.',
      'Chọn @. Ví dụ này không cần thêm người duyệt.', 'Pilih @. Contoh ini tidak memerlukan penyetuju lain.')),
  args => args[0].employee_id === lan.id && Number(args[0].amount) === 3000000);
  assert.equal(loan.state, 'running');
  await page.locator('.pbln-drawer .pbln-badge.is-running').waitFor();
  await show(page.locator('.pbln-dr-big'), lines.balance, undefined, { park: true });
  await kit.check('Lan has a running loan with exactly the three repayments shown', async () => {
    const { setup } = await office.call(model, 'get_board', []);
    assert.ok(setup.schemes.length && !setup.missing && setup.schemes.every(row => row.rule_id));
    assert.equal(await page.locator('.pbln-alert:not(.is-run)').count(), 0);
    const saved = await office.call(model, 'get_loan', [loan.id]);
    assert.deepEqual(saved.schedule, plan.rows.map(({ month, amount }) => ({ month, amount })));
    return saved.state === 'running' && saved.kind === 'loan' && saved.employee_id === lan.id &&
      saved.reason === reason && saved.balance_label === saved.amount_label &&
      await kit.text(page.locator('.pbln-dr-id h2')) === lan.name;
  });
}

module.exports = { meta, run };
