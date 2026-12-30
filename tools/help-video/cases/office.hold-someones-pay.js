const assert = require('node:assert/strict');
const { pay, words: w, steps, openSlip, slipReady, slipModel } = require('../pay-story');

const meta = pay('hold-someones-pay', 'payslips', 'Payslips', slipReady,
  w('Hold someone’s pay', 'Tạm giữ lương nhân viên', 'Tahan gaji karyawan'),
  w(['hold pay', 'hold someone’s pay', 'put pay on hold'], ['giữ lương', 'tạm giữ lương'], ['tahan gaji', 'menahan gaji']));

async function run(kit, { t }) {
  const { page, office } = kit;
  const { say, enter, click, show } = steps(kit);
  const { card, result } = await openSlip(kit, 'Minh Tran');
  assert.ok(result.hold.can_hold && !result.hold.on);
  await say(card.locator('.psr-card-net'), w('Check the amount. Only Minh’s payment needs to wait.',
    'Kiểm tra số tiền. Chỉ tạm giữ lương của Minh.', 'Periksa jumlahnya. Hanya pembayaran Minh yang perlu ditahan.'));
  await click(page.locator('.psr-hold.off button'), w('Below the breakdown, choose @.',
    'Dưới bảng chi tiết, chọn @.', 'Di bawah rincian, pilih @.'),
  w('Explain the hold', 'Ghi lý do', 'Tulis alasannya'));
  const reason = t('Waiting for bank details', 'Chờ xác nhận tài khoản ngân hàng');
  await enter(page.locator('#psr-hold-reason'), reason, w('Give a reason. Here we need to check the bank details.',
    'Ghi lý do. Ở đây cần kiểm tra tài khoản ngân hàng.', 'Tulis alasannya. Di sini kami perlu memeriksa rekening.'));
  await say(page.locator('.psr-hold-hint'), w('The payslip stays in the run. Payment and the email wait.',
    'Phiếu lương vẫn trong đợt lương. Việc trả tiền và gửi thư sẽ chờ.',
    'Slip tetap dalam proses gaji. Pembayaran dan email ditunda.'));
  const saved = await office.action(slipModel, 'hold_slip', () => click(page.locator('.psr-hold.ask button.primary'),
    w('Choose @ again to confirm.', 'Chọn lại @ để xác nhận.', 'Pilih @ lagi untuk mengonfirmasi.'),
    w('Confirm and check', 'Xác nhận và kiểm tra', 'Konfirmasi dan periksa')), args => args[0] === result.id);
  assert.ok(saved.ok && saved.detail.hold.on);
  await say(card.locator('.psr-hold-chip'), w('Look for the new mark beside Minh’s name.',
    'Xem dấu mới cạnh tên Minh.', 'Cari tanda baru di samping nama Minh.'));
  await show(page.locator('.psr-hold.on .psr-hold-why'), w('Check the saved reason and who placed the hold.',
    'Kiểm tra lý do đã lưu và người giữ lương.', 'Periksa alasan yang tersimpan dan siapa yang menahan gaji.'), undefined, { also: [page.locator('.psr-hold-meta')] });
  await say(page.locator('.psr-hold.on button'), w('Release the hold here only when it is safe to pay.',
    'Chỉ bỏ giữ lương ở đây khi có thể trả tiền.', 'Lepaskan penahanan di sini hanya jika pembayaran sudah aman.'));
  await kit.check('Only Minh is held and his net pay is unchanged', async () => {
    const d = await office.call(slipModel, 'get_slip_detail', [result.id]);
    const head = await office.call(slipModel, 'get_review_head', [Number(await page.locator('.psr-runsel').inputValue())]);
    return d.hold.on && d.hold.can_release && d.hold.reason === reason && d.hold.by === 'Hoa Pham' &&
      d.net === result.net && head.totals.held === 1 && await kit.text(page.locator('.psr-hold-why')) === reason;
  });
}

module.exports = { meta, run };
